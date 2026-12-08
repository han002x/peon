"""Claude Code harness (`@anthropic-ai/claude-code`, headless).

Runs one `claude -p` session per task. Claude Code runs in the serve container
while the task's files live in the task container, so every built-in tool is
turned off (`--tools ""`) and the model works only through MCP:

- `task_mcp.py` (a stdio MCP server) provides `shell`, `read_file`,
  `write_file` and `edit_file` inside the task container via
  `taskbridge.Relay`.
- The task's own MCP servers (documents, email, CAD, ...) are proxied through
  the same relay as HTTP MCP servers.

`--strict-mcp-config` and `--bare` keep any other configuration out, and
`CLAUDE_CONFIG_DIR`/`HOME` point at a scratch directory per task. Claude Code
reads `ANTHROPIC_BASE_URL` and `ANTHROPIC_API_KEY`, which the evaluator sets for
Claude models, and every model slot (main, small/fast, subagent) is pinned to
`MODEL_NAME` so it never asks the gateway for a model the entry did not
declare.

The `stream-json` events become protocol `log` and `usage` messages, and the
last assistant answer becomes `final_message`. Claude Code is stopped
`STOP_BEFORE_SEC` before the deadline. A run that ends on an API error or
crashes before answering is resumed in the same conversation (`--resume`), up
to `MAX_RUNS` runs.
"""

from __future__ import annotations

import collections
import json
import os
import pathlib
import re
import shutil
import sys
import tempfile
from typing import Any

import taskbridge

HERE = pathlib.Path(__file__).resolve().parent
# npm ci, from package-lock.json
CLAUDE = str(HERE / "node_modules" / ".bin" / "claude")
if not os.path.exists(CLAUDE):
  CLAUDE = shutil.which("claude") or CLAUDE
# claude --effort: low, medium, high, xhigh or max ("" leaves it to the CLI)
EFFORT = os.environ.get("CLAUDE_EFFORT", "max")
# stop claude this long before the deadline (less on short tasks) so its answer
# arrives
STOP_BEFORE_SEC = 90
MAX_RUNS = 3
# a resumed run needs at least this long to do useful work
MIN_RESUME_SEC = 180
TASK_TOOLS = ("shell", "read_file", "write_file", "edit_file")
# Claude Code accepts MCP server names of letters, digits, _ and -
SERVER_NAME = re.compile(r"[^A-Za-z0-9_-]")
# the model name on messages the CLI makes up itself, such as API errors
SYNTHETIC = "<synthetic>"
RESUME = (
    "Your previous run was interrupted. Continue the task where you left off."
)
NO_ANSWER = (
    "Stopped before a final answer; the work so far is in the task container."
)

# Environment for the claude subprocess.
CLAUDE_ENV = {
    # no telemetry, error reporting, auto-update or feedback calls: the egress
    # proxy only lets model requests through
    "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
    "DISABLE_AUTOUPDATER": "1",
    # without this the CLI drops a stream that is silent for 5-6 minutes
    # (docs/models.md), which long max-effort thinking can be
    "API_FORCE_IDLE_TIMEOUT": "0",
    # beta request features the Google Cloud route may refuse
    "CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS": "1",
    # load every MCP tool schema up front rather than behind a search tool,
    # which --tools "" removes
    "ENABLE_TOOL_SEARCH": "false",
    # MCP server startup and tool calls; a shell command may run 600 s
    "MCP_TIMEOUT": "120000",
    "MCP_TOOL_TIMEOUT": "900000",
    "MAX_MCP_OUTPUT_TOKENS": "50000",
    # bypassPermissions is refused as root unless the CLI knows it is sandboxed
    "IS_SANDBOX": "1",
    "NODE_NO_WARNINGS": "1",
}

SYSTEM_PROMPT = """You are an engineering agent. The task's files are in a remote Linux container with no internet
access; your local workspace is empty and is not where the work happens. Act on the container only through the tools of
the `{bridge}` MCP server: `mcp__{bridge}__shell` runs bash there (each call starts in {workdir}; a cd does not carry
over), and `mcp__{bridge}__read_file`, `mcp__{bridge}__write_file` and `mcp__{bridge}__edit_file` read and change its
files (read_file shows png/jpeg/gif/webp images). Paths are container paths; relative paths resolve against {workdir}.
{apps}
You are working on an engineering task. Read the whole instruction and the files it points to, put every deliverable
exactly where and in the format the instruction asks, and check what you wrote. Work in small, verified steps and run
calculations with python3 in the container rather than by hand. Write each deliverable early and improve it as you go.
When you are done, reply with a short summary of what you delivered and where, the key results, and any assumptions you
made.{time}
"""
TIME_NOTE = (
    " You have about {minutes} minutes in all; leave time to finish the"
    " deliverables."
)
# Carried over from my-harness (harness.py WORKFLOW_NOTE).
WORKFLOW_NOTE = """

Use an iterative engineering workflow: establish a sourced, revision-aware basis
of facts, assumptions, mandatory requirements, design variables and required
deliverables; build a complete first candidate early; then validate inputs,
physical calculations, hard constraints and deliverables independently. Record
unknowns rather than guessing a pass. Route bad sources to the basis, bad
equations to the model, failed constraints to design, and export mismatches to
deliverable generation. Recheck shared constraints and interfaces after changes.
Preserve the best complete feasible candidate and the best complete honest
candidate if none is feasible. Optimize only after mandatory checks pass. Review
tasks may require findings rather than a new physical design. Do not consult
grader or reference files or detect benchmark tasks by identity.

A generic ledger helper is available in the container at {helper}. Run
`python3 {helper} --help` there. For `evaluate`, give it three paths: a basis
JSON, candidate JSON, and ledger JSON. The basis contains a `requirements` list
with unique `id`, boolean `mandatory`, `source`, and, for numeric limits,
`operator`, `limit`, and `unit`. The candidate contains a unique `version` and
`checks` with `requirement_id`, independently computed `observed`, matching
`unit`, `evidence`, and optional `failure_type` (input, assumption, model,
physics, design, deliverable). For a non-numeric check set requirement `kind` to
`manual` and provide check `status` and evidence. Unknown or unsupported checks
stay unresolved. Re-evaluate after each change. For snapshot preservation, set
candidate `complete` to true and `artifacts` to a list of existing file paths
with distinct names; copies are stored beside the ledger. Set basis
`objective_direction` to `minimize` or `maximize` and candidate `objective` to a
numeric value if applicable. The ledger's `best_version` prefers a passing
complete snapshot, then the objective; when no candidate passes it chooses the
complete snapshot with fewest unresolved or failed mandatory checks. Candidates
based on an older changed basis must be rechecked. Keep the ledger and
snapshots outside the graded output, and copy the chosen files to their
required locations before finishing. `package` checks required ZIP member names
and integrity; it is not a physical or semantic validation. The helper never
replaces discipline-specific checks. Use project-specified formats and file
paths for all final deliverables.
"""


def system_prompt(
    session: taskbridge.Session,
    bridge: str,
    apps: list[str],
    helper: str | None = None,
) -> str:
  """Returns Claude Code's system prompt for a task.

  Args:
    session: Active task session.
    bridge: MCP server name of `task_mcp.py`.
    apps: Descriptions of the task's own MCP servers.
    helper: Container path of `engineering_workflow.py`, if installed.

  Returns:
    The system prompt, with the minutes left before claude is stopped.
  """
  left = session.time_left()
  minutes = (
      None
      if left is None
      else int(taskbridge.time_share(left, STOP_BEFORE_SEC) // 60)
  )
  note = (
      "The task also offers apps through these MCP servers: "
      + ", ".join(apps)
      + ".\n"
      if apps
      else ""
  )
  text = SYSTEM_PROMPT.format(
      bridge=bridge,
      workdir=session.workdir,
      apps=note,
      time="" if minutes is None else TIME_NOTE.format(minutes=minutes),
  )
  if helper:
    text += WORKFLOW_NOTE.format(helper=helper)
  return text


async def install_workflow(session: taskbridge.Session) -> str | None:
  """Copies the workflow helper to a fresh temp directory in the container.

  Args:
    session: Active task session.

  Returns:
    The helper's container path, or `None` if it could not be installed.
  """
  try:
    result = await session.exec("mktemp -d /tmp/ple-engineering-XXXXXXXX")
    directory = result.get("output", "").strip()
    if (
        result.get("exit_code") != 0
        or not directory.startswith("/tmp/ple-engineering-")
        or "\n" in directory
    ):
      raise RuntimeError("could not create task workflow directory")
    path = directory + "/engineering_workflow.py"
    await session.write_file(
        path, (HERE / "engineering_workflow.py").read_bytes()
    )
    return path
  except (taskbridge.TaskError, OSError, RuntimeError) as exc:
    await session.log(f"engineering workflow helper unavailable: {exc}")
    return None


def server_name(name: str, taken: set[str]) -> str:
  """Returns an MCP server name Claude Code accepts and no other server has.

  Args:
    name: The task's name for the server.
    taken: Names already in use.

  Returns:
    `name` with unsupported characters replaced, suffixed if needed.
  """
  base = SERVER_NAME.sub("_", name) or "server"
  out, n = base, 1
  while out in taken:
    n += 1
    out = f"{base}{n}"
  return out


async def tool_count(session: taskbridge.Session, url: str) -> int:
  """Counts the tools of one of the task's MCP servers.

  Args:
    session: Active task session.
    url: URL of the MCP server inside the task container.

  Returns:
    The number of tools the server lists.
  """
  client = taskbridge.MCPClient(session, url, client="claude-code-harness")
  await client.initialize()
  return len(await client.list_tools())


async def mcp_config(
    session: taskbridge.Session, relay: taskbridge.Relay
) -> tuple[dict[str, Any], str, list[str]]:
  """Builds Claude Code's `--mcp-config` for a task.

  Args:
    session: Active task session.
    relay: Local HTTP relay for the task container.

  Returns:
    A tuple of `(config, bridge, apps)`: the config JSON object, the server
    name of `task_mcp.py`, and descriptions of the task's own MCP servers.
  """
  taken: set[str] = set()
  remote: list[tuple[str, dict[str, Any]]] = []
  for server in session.mcp_servers:
    name = server_name(str(server.get("name") or "server"), taken)
    taken.add(name)
    remote.append((name, server))
  bridge = server_name("task", taken)
  servers: dict[str, Any] = {
      bridge: {
          "type": "stdio",
          "command": sys.executable,
          "args": ["-I", str(HERE / "task_mcp.py")],
          "env": {
              "TASK_RELAY_URL": relay.url,
              "TASK_WORKDIR": session.workdir,
          },
      }
  }
  apps = []
  for name, server in remote:
    servers[name] = {"type": "http", "url": relay.mcp_url(server["name"])}
    try:
      count = await tool_count(session, server["url"])
    except Exception as exc:  # pylint: disable=broad-exception-caught
      await session.log(
          f"MCP server {server['name']}: could not list its tools ({exc})"
      )
      apps.append(f"`{name}` (tools named mcp__{name}__<tool>)")
      continue
    await session.log(f"MCP server {server['name']}: {count} tools")
    apps.append(f"`{name}` ({count} tools, named mcp__{name}__<tool>)")
  return {"mcpServers": servers}, bridge, apps


def text_of(message: dict[str, Any]) -> str:
  """Returns the text blocks of an assistant message, joined."""
  return "\n".join(
      str(block.get("text") or "")
      for block in message.get("content") or []
      if isinstance(block, dict) and block.get("type") == "text"
  ).strip()


class Run:
  """Tracks the `stream-json` events of one claude process."""

  def __init__(self, session: taskbridge.Session):
    self.session = session
    self.session_id: str | None = None
    self.result: dict[str, Any] | None = None
    self.replies = 0  # assistant events, of any content
    self.answer = ""  # the latest assistant text
    self.tools: collections.Counter[str] = collections.Counter()
    # message id -> latest usage seen for it
    self.usage: dict[str, dict[str, Any]] = {}

  async def on_event(self, event: dict[str, Any]) -> None:
    """Processes one decoded `stream-json` event.

    Args:
      event: The event object.
    """
    kind = event.get("type")
    if isinstance(event.get("session_id"), str):
      self.session_id = event["session_id"]
    if kind == "system":
      sub = event.get("subtype")
      if sub == "init":
        servers = event.get("mcp_servers") or []
        await self.session.log(
            f"claude: model {event.get('model')}, {len(event.get('tools') or [])}"
            " tools, MCP "
            + ", ".join(f"{s.get('name')}={s.get('status')}" for s in servers)
        )
      elif sub in ("api_retry", "compact_boundary"):
        await self.session.log(f"claude: {sub} {json.dumps(event)[:300]}")
    elif kind == "assistant":
      message = event.get("message") or {}
      if message.get("model") == SYNTHETIC:
        # an error the CLI reports as a message ("API Error: ..."), not an
        # answer from the model
        await self.session.log(f"claude: {text_of(message)[:500]}")
        return
      self.replies += 1
      if isinstance(message.get("usage"), dict):
        self.usage[str(message.get("id"))] = message["usage"]
      text = text_of(message)
      if text:
        self.answer = text
        self.session.final_message = text
      for block in message.get("content") or []:
        if isinstance(block, dict) and block.get("type") == "tool_use":
          self.tools[str(block.get("name"))] += 1
          await self.session.log(
              f"claude: {block.get('name')}"
              f" {json.dumps(block.get('input'))[:300]}"
          )
    elif kind == "result":
      self.result = event
      answer = event.get("result")
      if not event.get("is_error") and isinstance(answer, str) and answer.strip():
        self.answer = answer.strip()
        self.session.final_message = self.answer
      await self.session.log(
          f"claude: result {event.get('subtype')}, error"
          f" {bool(event.get('is_error'))}, {event.get('num_turns')} turns,"
          f" {event.get('duration_ms')} ms"
          + (
              f": {str(answer)[:300]}"
              if event.get("is_error")
              else ""
          )
      )

  async def on_line(self, line: bytes) -> None:
    """Parses one stdout line from claude and passes it to `on_event`."""
    try:
      event = json.loads(line)
    except ValueError:
      return
    if isinstance(event, dict):
      await self.on_event(event)

  def totals(self) -> dict[str, int]:
    """Returns this run's token usage.

    The result event's usage covers the whole run; without one (the process
    was stopped), the per-message usage seen so far is summed.
    """
    sources = (
        [self.result["usage"]]
        if self.result and isinstance(self.result.get("usage"), dict)
        else list(self.usage.values())
    )
    out = collections.Counter()
    for usage in sources:
      for key in (
          "input_tokens",
          "output_tokens",
          "cache_read_input_tokens",
          "cache_creation_input_tokens",
      ):
        value = usage.get(key)
        if isinstance(value, int) and not isinstance(value, bool):
          out[key] += value
    return dict(out)

  def failed(self) -> bool:
    """Whether the run ended without a usable answer (crash or API error)."""
    return self.result is None or bool(self.result.get("is_error"))


def argv(
    model: str,
    mcp_path: pathlib.Path,
    prompt: str,
    resume: str | None = None,
) -> list[str]:
  """Returns the claude command line for one run.

  Args:
    model: Model name to call.
    mcp_path: Path of the `--mcp-config` file.
    prompt: System prompt.
    resume: Session ID to resume, if any.

  Returns:
    The argument list.
  """
  return [
      CLAUDE,
      "-p",
      "--bare",
      "--output-format",
      "stream-json",
      "--verbose",
      # no built-in tools: they would act on the serve container
      "--tools",
      "",
      "--strict-mcp-config",
      "--mcp-config",
      str(mcp_path),
      "--model",
      model,
      *(["--effort", EFFORT] if EFFORT else []),
      "--permission-mode",
      "bypassPermissions",
      "--disable-slash-commands",
      "--system-prompt",
      prompt,
      *(["--resume", resume] if resume else []),
  ]


def model_env() -> dict[str, str]:
  """Returns the model variables for claude.

  Claude models get `ANTHROPIC_BASE_URL` from the evaluator. For a local
  plumbing test on a non-Claude model through `kit/model_proxy` (LiteLLM serves
  Anthropic Messages for every model), the OpenAI-style gateway URL is used.
  """
  model = os.environ["MODEL_NAME"]
  env = {
      # every model slot is the declared model
      "ANTHROPIC_MODEL": model,
      "ANTHROPIC_SMALL_FAST_MODEL": model,
      "ANTHROPIC_DEFAULT_HAIKU_MODEL": model,
      "ANTHROPIC_DEFAULT_SONNET_MODEL": model,
      "ANTHROPIC_DEFAULT_OPUS_MODEL": model,
      "CLAUDE_CODE_SUBAGENT_MODEL": model,
  }
  if not os.environ.get("ANTHROPIC_BASE_URL") and os.environ.get(
      "MODEL_BASE_URL"
  ):
    env["ANTHROPIC_BASE_URL"] = os.environ["MODEL_BASE_URL"].removesuffix("/v1")
    env["ANTHROPIC_API_KEY"] = os.environ.get("MODEL_API_KEY", "")
  return env


async def solve(session: taskbridge.Session) -> str:
  """Runs Claude Code on one task and returns its final answer.

  Args:
    session: Active task session.

  Returns:
    The final message.

  Raises:
    RuntimeError: If claude exits before the model produced any reply.
  """
  model = os.environ["MODEL_NAME"]
  runs: list[Run] = []
  with tempfile.TemporaryDirectory(
      prefix="claude-",
      dir=os.environ.get("HOME") or None,
      ignore_cleanup_errors=True,
  ) as scratch:
    root = pathlib.Path(scratch)
    home, config, work = root / "home", root / "config", root / "work"
    for d in (home, config, work):
      d.mkdir()
    helper = await install_workflow(session)
    async with taskbridge.Relay(session) as relay:
      servers, bridge, apps = await mcp_config(session, relay)
      mcp_path = root / "mcp.json"
      mcp_path.write_text(json.dumps(servers, indent=2))
      prompt = system_prompt(session, bridge, apps, helper)
      env = relay.env({
          **os.environ,
          **CLAUDE_ENV,
          **model_env(),
          "HOME": str(home),
          "CLAUDE_CONFIG_DIR": str(config),
      })
      stdin, resume = session.instruction, None
      for n in range(MAX_RUNS):
        run = Run(session)
        runs.append(run)
        done = await taskbridge.run_process(
            argv(model, mcp_path, prompt, resume),
            session,
            env=env,
            cwd=str(work),
            on_line=run.on_line,
            stdin=stdin.encode(),
            stop_before_sec=STOP_BEFORE_SEC,
            log_prefix="claude: ",
        )
        usage = run.totals()
        if usage:
          # the protocol's input count includes cached prompt tokens
          await session.usage(
              model,
              input_tokens=usage.get("input_tokens", 0)
              + usage.get("cache_read_input_tokens", 0)
              + usage.get("cache_creation_input_tokens", 0),
              output_tokens=usage.get("output_tokens", 0),
              cache_read_tokens=usage.get("cache_read_input_tokens", 0),
          )
        resume = run.session_id or resume
        left = session.time_left()
        if (
            done.stopped
            or not run.failed()
            or not resume
            or n + 1 == MAX_RUNS
            or (left is not None and left < STOP_BEFORE_SEC + MIN_RESUME_SEC)
        ):
          break
        await session.log(
            f"claude exited with {done.code} without an answer; resuming"
            f" session {resume}"
        )
        stdin = RESUME
  tools = sum((r.tools for r in runs), collections.Counter())
  await session.log(f"claude: {len(runs)} run(s), tools {dict(tools)}")
  if not any(r.replies for r in runs):
    raise RuntimeError(
        f"claude exited with {done.code} before the model answered:"
        f" {done.stderr[-2000:]}"
    )
  return session.final_message or NO_ANSWER
