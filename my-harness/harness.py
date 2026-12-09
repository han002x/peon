# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Pi coding agent harness (`@earendil-works/pi-coding-agent`).

Runs one headless Pi session per task. Pi runs in the serve container while the
task's files live in the task container. `task-tools.ts` replaces Pi's built-in
`read`, `write`, `edit`, and `bash` tools with versions that operate on the task
container through `taskbridge.Relay`, and the task's MCP servers are proxied
through the same relay. Pi's agent loop handles model calls, tool execution,
retries, and conversation compaction, returning its last response as the final
message.

The model is configured from the environment variables set by the evaluator in
`models.json` for each task. Claude and Gemini models use their native APIs
under Pi's built-in provider names (`anthropic` and `google`) so Pi's catalog
supplies their limits, thinking support, and image input capabilities. Any other
model uses the OpenAI-compatible `MODEL_BASE_URL` and `MODEL_API_KEY` under a
custom `model` provider with `UNKNOWN_MODEL` limits.
"""

from __future__ import annotations

import asyncio
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
from typing import Any

import taskbridge
import trace_journal

HERE = pathlib.Path(__file__).resolve().parent
# npm ci, from package-lock.json
PI = shutil.which("pi") or str(HERE / "node_modules" / ".bin" / "pi")
# pi's --thinking level: off, minimal, low, medium, high, xhigh or max
THINKING = "max"
# stop pi this long before the deadline (less on short tasks) so its answer
# arrives
STOP_BEFORE_SEC = 90
CATALOG_TIMEOUT_SEC = 30
# Pi settings: retry failed requests up to 8 times with exponential backoff
# from 2 s to 60 s (~4 minutes total, versus Pi's 14 s default), set a 1-hour
# HTTP idle timeout so long max-effort thinking is not cut off at 5 minutes,
# and keep `streaming` cache warming so Pi refreshes Claude's prompt cache
# during long commands.
SETTINGS = {
    "defaultProjectTrust": "never",
    "quietStartup": True,
    "cacheWarming": "streaming",
    "retry": {"maxRetries": 8, "baseDelayMs": 2000, "maxAgentDelayMs": 60000},
    "httpIdleTimeoutMs": 3_600_000,
}
# Request features the Google Cloud route for Claude refuses. pi leaves them
# out, and the Anthropic API works without them too.
COMPAT = {
    "supportsStrictTools": False,
    "supportsMidConvoEffort": False,
    "supportsMidConvoSystemMessages": False,
    "supportsMidConvoToolChanges": False,
}
# A model pi's catalog does not know gets these limits; tune them for yours.
# Gemini 4 Argon limits; `reasoning` stays unset (Argon rejects Pi's budget).
UNKNOWN_MODEL = {"input": ["text"], "contextWindow": 1048576, "maxTokens": 65536}
NOTE = (
    "You are working on an engineering task. Your tools act on the task's Linux"
    " container, whose working directory is {workdir}; it has no internet"
    " access. Read the whole instruction and the files it points to, put every"
    " deliverable exactly where and in the format the instruction asks, and"
    " check what you wrote. When you are done, reply with a short summary of"
    " what you delivered and where."
)
TIME_NOTE = (
    " You have about {minutes} minutes in all; leave time to finish the"
    " deliverables."
)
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

A generic ledger helper is available at {helper}. Run `python3 {helper} --help`.
For `evaluate`, give it three paths: a basis JSON, candidate JSON, and ledger
JSON. The basis contains a `requirements` list with unique `id`, boolean
`mandatory`, `source`, and, for numeric limits, `operator`, `limit`, and `unit`.
The candidate contains a unique `version` and `checks` with `requirement_id`,
independently computed `observed`, matching `unit`, `evidence`, and optional
`failure_type` (input, assumption, model, physics, design, deliverable). For a
non-numeric check set requirement `kind` to `manual` and provide check `status`
and evidence. Unknown or unsupported checks stay unresolved. Re-evaluate after
each change. For snapshot preservation, set candidate `complete` to true and
`artifacts` to a list of existing file paths with distinct names; copies are
stored beside the ledger. Set basis `objective_direction` to `minimize` or
`maximize` and candidate `objective` to a numeric value if applicable. The
ledger's `best_version` prefers a passing complete snapshot, then the objective;
when no candidate passes it chooses the complete snapshot with fewest unresolved
or failed mandatory checks. Candidates based on an older changed basis must be
rechecked. Keep the ledger and snapshots outside the graded output, and copy
the chosen files to their required locations before finishing.
`package` checks required ZIP member names and integrity; it is not a physical
or semantic validation. The helper never replaces discipline-specific checks.
Use project-specified formats and file paths for all final deliverables.
"""
TRACE_NOTE = """

For this local diagnostic run only, the sibling trace_journal.py can record
higher-level steps independently of the ledger. Use --run local --task task
--actor worker and --journal {journal}, outside the deliverable. The task ID is
opaque; do not infer benchmark identity. Use an explicitly authorized workdir
as --root, actual relative input/output paths under it, an explicit attempt
and action, and a unique step ID. Record begin before work and finish after
with the actual exit and gate report if available. Unknown I/O is not empty.
Link only explicitly known dependencies. Run the sibling script with --help
for flags. Preserve the workflow, gate decisions, and deadline; do not invent
steps or record secrets, raw commands, hidden files, or arbitrary results.
"""


def trace_enabled() -> bool:
  return os.environ.get('PLE_HARNESS_TRACE') == '1'


def note(session: taskbridge.Session, helper: str | None = None) -> str:
  """Returns the text appended to Pi's system prompt for a task.

  Pi is stopped `STOP_BEFORE_SEC` before the deadline, so the prompt note
  reports the remaining time available before that cutoff.

  Args:
    session: Active task session.

  Returns:
    `NOTE` for the task's workdir, plus `TIME_NOTE` when the task has a limit.
  """
  left = session.time_left()
  text = NOTE.format(workdir=session.workdir)
  if helper:
    text += WORKFLOW_NOTE.format(helper=helper)
    if trace_enabled():
      text += TRACE_NOTE.format(journal=str(pathlib.PurePosixPath(helper).with_name('worker.jsonl')))
  if left is None:
    return text
  return text + TIME_NOTE.format(minutes=int(left // 60))


async def install_workflow(session: taskbridge.Session) -> str | None:
  """Install the generic helper in an isolated task-container temp directory."""
  try:
    result = await session.exec('mktemp -d /tmp/ple-engineering-XXXXXXXX')
    directory = result.get('output', '').strip()
    if result.get('exit_code') != 0 or not directory.startswith('/tmp/ple-engineering-') or '\n' in directory:
      raise RuntimeError('could not create task workflow directory')
    path = directory + '/engineering_workflow.py'
    await session.write_file(path, (HERE / 'engineering_workflow.py').read_bytes())
    if trace_enabled():
      try:
        await session.write_file(directory + '/trace_journal.py', (HERE / 'trace_journal.py').read_bytes())
      except (taskbridge.TaskError, OSError) as exc:
        await session.log('harness journal helper unavailable: ' + type(exc).__name__)
    return path
  except (taskbridge.TaskError, OSError, RuntimeError) as exc:
    await session.log(f'engineering workflow helper unavailable: {exc}')
    return None


def provider() -> tuple[str, dict[str, Any]]:
  """Returns the Pi provider name and its `models.json` entry.

  Returns:
    A tuple of `(provider_name, provider_config)`.
  """
  if os.environ.get("ANTHROPIC_BASE_URL"):
    return "anthropic", {
        "baseUrl": os.environ["ANTHROPIC_BASE_URL"],
        "api": "anthropic-messages",
        "apiKey": "$ANTHROPIC_API_KEY",
        "compat": COMPAT,
    }
  if os.environ.get("GOOGLE_GEMINI_BASE_URL"):
    return "google", {
        "baseUrl": os.environ["GOOGLE_GEMINI_BASE_URL"] + "/v1beta",
        "api": "google-generative-ai",
        "apiKey": "$GEMINI_API_KEY",
    }
  return "model", {
      "baseUrl": os.environ["MODEL_BASE_URL"],
      "api": "openai-completions",
      "apiKey": "$MODEL_API_KEY",
  }


def in_catalog(name: str, model: str, env: dict[str, str]) -> bool:
  """Checks whether Pi's built-in model catalog recognizes `model`.

  If the probe hangs beyond `CATALOG_TIMEOUT_SEC` or fails, returns `False` so
  the model is configured explicitly with `UNKNOWN_MODEL` limits.

  Args:
    name: Provider name (`anthropic`, `google`, or `model`).
    model: Model identifier string.
    env: Subprocess environment variables for the Pi CLI probe.

  Returns:
    `True` if `(name, model)` appears in `pi --list-models`, else `False`.
  """
  try:
    out = subprocess.run(
        [PI, "--offline", "--list-models", model],
        env=env,
        capture_output=True,
        text=True,
        timeout=CATALOG_TIMEOUT_SEC,
        check=False,
    ).stdout
  except (subprocess.TimeoutExpired, OSError):
    return False
  return any(line.split()[:2] == [name, model] for line in out.splitlines())


def configure(
    agent_dir: pathlib.Path,
    relay: taskbridge.Relay,
    session: taskbridge.Session,
    env: dict[str, str],
) -> tuple[str, str]:
  """Writes Pi's model, settings, and MCP configuration files for a task.

  Args:
    agent_dir: Directory where Pi reads its configuration files.
    relay: Local HTTP relay for the task container and its MCP servers.
    session: Active task session.
    env: Environment dictionary passed to Pi subprocesses.

  Returns:
    A tuple of `(provider_name, model_name)`.
  """
  model = os.environ["MODEL_NAME"]
  name, config = provider()
  models = agent_dir / "models.json"
  # `pi --list-models` reads the provider here
  models.write_text(json.dumps({"providers": {name: config}}))
  if not in_catalog(name, model, env):
    config["models"] = [{"id": model, "name": model, **UNKNOWN_MODEL}]
    models.write_text(json.dumps({"providers": {name: config}}))
  (agent_dir / "settings.json").write_text(json.dumps(SETTINGS))
  servers = {
      s["name"]: {"url": relay.mcp_url(s["name"]), "timeout": 300}
      for s in session.mcp_servers
  }
  (agent_dir / "mcp.json").write_text(json.dumps({"mcpServers": servers}))
  return name, model


class Run:
  """Tracks JSON stream events from a single Pi subprocess run."""

  def __init__(self, session: taskbridge.Session, model: str):
    self.session, self.model, self.replies = session, model, 0

  async def on_event(self, event: dict[str, Any]) -> None:
    """Processes a parsed JSON event from Pi, updating final message and usage.

    Args:
      event: Decoded JSON event dictionary from Pi's stdout stream.
    """
    kind, message = event.get("type"), event.get("message") or {}
    if kind == "message_end" and message.get("role") == "assistant":
      self.replies += 1
      text = "\n".join(
          b.get("text", "")
          for b in message.get("content") or []
          if b.get("type") == "text"
      )
      if text.strip():
        self.session.final_message = text.strip()
      if message.get("stopReason") == "error":
        await self.session.log(
            f"pi: model error: {message.get('errorMessage')}"
        )
      # input_tokens counts cached prompt tokens too
      u = message.get("usage") or {}
      await self.session.usage(
          self.model,
          input_tokens=u.get("input", 0)
          + u.get("cacheRead", 0)
          + u.get("cacheWrite", 0),
          output_tokens=u.get("output", 0),
          cache_read_tokens=u.get("cacheRead", 0),
      )
    elif kind == "tool_execution_start":
      await self.session.log(
          f"pi: {event.get('toolName')} {json.dumps(event.get('args'))[:300]}"
      )
    elif kind in ("auto_retry_start", "compaction_start"):
      await self.session.log(f"pi: {kind} {json.dumps(event)[:300]}")

  async def on_line(self, line: bytes) -> None:
    """Parses a raw stdout line from Pi as JSON and forwards it to `on_event`.

    Args:
      line: Raw line bytes emitted by Pi.
    """
    try:
      event = json.loads(line)
    except ValueError:
      return
    if isinstance(event, dict):
      await self.on_event(event)


async def export_workflow_journal(session: taskbridge.Session, helper: str | None) -> bool:
  """Send only validated explicit step metadata over the existing log channel."""
  if not helper or session.cancelled.is_set():
    return False
  try:
    raw = await session.read_file(str(pathlib.PurePosixPath(helper).with_name('worker.jsonl')))
    if len(raw) > 8 * 1024 * 1024 or (raw and not raw.endswith(b'\n')):
      raise ValueError('Invalid journal size or incomplete record')
    rows = [trace_journal.strict_json(line) for line in raw.splitlines()]
    trace_journal.validate_stream(rows, ('local', 'task', 'worker'))
    for row in rows:
      if session.cancelled.is_set():
        return False
      await session.log('HARNESS_STEP_V1 ' + trace_journal.encode_record(row).rstrip('\n'))
    return bool(rows)
  except (OSError, ValueError, TypeError, KeyError, RuntimeError, taskbridge.TaskError) as exc:
    if not session.cancelled.is_set():
      await session.log('harness journal unavailable: '+type(exc).__name__)
    return False


async def solve(session: taskbridge.Session) -> str:
  """Runs Pi on a single task and returns the final response.

  Creates an isolated temporary agent home, configures tools and MCP servers to
  communicate through `taskbridge.Relay`, and feeds the task instruction on
  standard input.

  Args:
    session: Active task session.

  Returns:
    The final message produced by Pi.

  Raises:
    RuntimeError: If Pi exits before the model produces any assistant reply.
  """
  with tempfile.TemporaryDirectory(
      prefix="pi-",
      dir=os.environ.get("HOME") or None,
      ignore_cleanup_errors=True,
  ) as scratch:
    agent_dir, work = (
        pathlib.Path(scratch) / "agent",
        pathlib.Path(scratch) / "work",
    )
    agent_dir.mkdir()
    work.mkdir()
    helper = await install_workflow(session)
    async with taskbridge.Relay(session) as relay:
      env = relay.env()
      env.update(
          PI_CODING_AGENT_DIR=str(agent_dir),
          PI_OFFLINE="1",
          PI_SKIP_VERSION_CHECK="1",
          PI_TELEMETRY="0",
          NODE_NO_WARNINGS="1",
          TASK_WORKDIR=session.workdir,
      )
      name, model = await asyncio.to_thread(
          configure, agent_dir, relay, session, env
      )
      argv = [
          PI,
          "--print",
          "--mode",
          "json",
          "--no-session",
          "-nc",
          "-ns",
          "-np",
          "-na",
          "-e",
          str(HERE / "task-tools.ts"),
          "--provider",
          name,
          "--model",
          model,
          "--thinking",
          THINKING,
          "--append-system-prompt",
          note(session, helper),
      ]
      run = Run(session, model)
      cancelling = False
      try:
        done = await taskbridge.run_process(
            argv,
            session,
            env=env,
            cwd=str(work),
            on_line=run.on_line,
            stdin=session.instruction.encode(),
            stop_before_sec=STOP_BEFORE_SEC,
            log_prefix="pi: ",
        )
      except (asyncio.CancelledError, taskbridge.Cancelled):
        cancelling = True
        raise
      finally:
        if trace_enabled() and helper and not cancelling and not session.cancelled.is_set():
          left = session.time_left()
          budget = 5 if left is None else min(5, left - 1)
          if budget > 0:
            try:
              await asyncio.wait_for(export_workflow_journal(session, helper), budget)
            except (asyncio.CancelledError, taskbridge.Cancelled):
              raise
            except Exception:
              # Diagnostics are best-effort and must not override solver results.
              pass
  if not run.replies:
    raise RuntimeError(
        f"pi exited with {done.code} before the model answered:"
        f" {done.stderr[-2000:]}"
    )
  return session.final_message or "(pi stopped without a final message)"
