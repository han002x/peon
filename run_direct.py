"""Run a harness on PLE tasks without Harbor; copy deliverables to output/<task>/results/.

Uses the kit's serve stack, relay and DockerExecutor (as `kit check` does), with
the task container on `--network none`. No grading.

  cd ple-kit && uv run python ../run_direct.py --env-file local.env TASK [TASK ...]

`--harness DIR` picks the entry (default: my-harness); `--out DIR` the output folder.
"""

from __future__ import annotations

import argparse
import asyncio
import functools
import json
import os
import pathlib
import subprocess
import sys
import time
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent
KIT = ROOT / "ple-kit"
sys.path.insert(0, str(KIT))

from kit import check, protocol, relay, spec, stack  # noqa: E402
from kit import build  # noqa: E402

TASKS = ROOT / "ple" / "tasks"
OUT = ROOT / "output"
HARNESS = ROOT / "my-harness"


def sh(*argv, check_=True, **kw):
  return subprocess.run(argv, check=check_, text=True, capture_output=True, **kw)


def log(task, msg):
  print(f"[{time.strftime('%H:%M:%S')}] {task}: {msg}", flush=True)


def build_serve_image(harness: pathlib.Path) -> tuple[spec.Submission, str]:
  sub = spec.load(str(harness))
  work = build.work_dir(sub.name, None, src=str(harness))
  with build.locked(work):
    prep = build.prepare(sub, build.stage(harness, work / "source"), work, rebuild=False)
  return sub, prep.image


async def wait_healthy(task, container, hc):
  """Runs the task's healthcheck (which also starts its apps) until it passes."""
  deadline = time.monotonic() + hc.get("start_period_sec", 600) + 600
  while time.monotonic() < deadline:
    r = await asyncio.to_thread(
        sh, "docker", "exec", container, "bash", "-c", hc["command"], check_=False,
        timeout=hc.get("timeout_sec", 60) + 30)
    if r.returncode == 0:
      return
    await asyncio.sleep(hc.get("start_interval_sec", 5))
  raise RuntimeError(f"{task}: healthcheck never passed")


async def run_task(task: str, sub, serve_image: str, values: dict, memory_mb: int | None,
                   out: pathlib.Path = OUT):
  tdir = TASKS / task
  conf = tomllib.loads((tdir / "task.toml").read_text())
  env_conf = conf.get("environment", {})
  workdir = env_conf.get("workdir", "/app")
  artifacts = conf.get("artifacts", [])
  mcp = [{"name": s["name"], "url": s["url"], "transport": s.get("transport", "streamable-http")}
         for s in env_conf.get("mcp_servers", [])]
  timeout = float(conf.get("agent", {}).get("timeout_sec", 21600))
  instruction = (tdir / "instruction.md").read_text()
  edir = tdir / "environment"
  if not (edir / "Dockerfile").exists():
    raise RuntimeError(f"{task}: no Dockerfile in environment/ (unsupported layout)")

  dest = out / task
  (dest / "results").mkdir(parents=True, exist_ok=True)
  image = f"ple-direct-{task}"
  log(task, f"building task image {image}")
  r = await asyncio.to_thread(sh, "docker", "build", "-q", "-t", image, str(edir), check_=False)
  if r.returncode:
    raise RuntimeError(f"{task}: docker build failed: {r.stderr[-2000:]}")

  container = f"ple-direct-{task}-{os.getpid()}"
  mem = memory_mb or env_conf.get("memory_mb", 8192)
  await asyncio.to_thread(sh, "docker", "rm", "-f", container, check_=False)
  await asyncio.to_thread(
      sh, "docker", "run", "-d", "--name", container, "--network", "none",
      "--label", f"{stack.LABEL}={container}",
      f"--memory={mem}m", f"--cpus={env_conf.get('cpus', 4)}",
      "-w", workdir, "--entrypoint", "sleep", image, "infinity")
  st = None
  try:
    if env_conf.get("healthcheck"):
      log(task, "waiting for task apps (healthcheck)")
      await wait_healthy(task, container, env_conf["healthcheck"])
    rt = check.runtime(sub, values, None)
    st = stack.Stack(run=f"direct-{task}"[:40])
    with check.private_env_file(rt.env) as env_file:
      await stack.settled(functools.partial(
          st.start, image=serve_image, command=spec.fill(sub.serve, protocol.PORT),
          env_file=str(env_file), allow=rt.allow, exceptions=rt.exceptions), st.stop)
    log(task, f"serve stack up at {st.url}; running harness (limit {timeout/3600:.1f} h)")
    rl = relay.Relay(relay.DockerExecutor(container), workdir=workdir,
                     mcp_servers=relay.neutral_names(mcp) if mcp else None,
                     agent_timeout_sec=timeout, stack=st)
    rl.start_clock()
    ws = await rl.connect(st.url, alive=lambda: asyncio.to_thread(st.running), start=st.started_at)
    started = time.monotonic()
    o = await rl.run(ws, instruction)
    log(task, f"harness ended: {o.status} {o.reason or ''} after {(time.monotonic()-started)/60:.0f} min")
    (dest / "final_message.md").write_text(o.final_message or "")
    (dest / "outcome.json").write_text(json.dumps(
        {"status": o.status, "reason": o.reason, "minutes": round((time.monotonic()-started)/60, 1),
         "requests": o.requests, "kinds": o.kinds, "usage": o.usage, "models": o.models}, indent=2))
    (dest / "harness.log").write_text(check.scrub("\n".join(o.log), check.secret_values(values)))
    with open(dest / "serve.log", "wb") as f:
      f.write(check.scrub(st.logs("serve").decode("utf-8", "replace"),
                          check.secret_values(values)).encode())
  finally:
    # copy deliverables even after a failure
    for path in artifacts:
      r = await asyncio.to_thread(sh, "docker", "cp", f"{container}:{path}", str(dest / "results"), check_=False)
      log(task, f"copied {path}" if r.returncode == 0 else f"missing {path}: {r.stderr.strip()[:200]}")
    if st:
      with __import__("contextlib").suppress(Exception):
        await asyncio.to_thread(st.stop)
    await asyncio.to_thread(sh, "docker", "rm", "-f", container, check_=False)


async def main():
  ap = argparse.ArgumentParser()
  ap.add_argument("tasks", nargs="+")
  ap.add_argument("--env-file", default=str(KIT / "local.env"))
  ap.add_argument("--memory-mb", type=int, help="cap task container memory")
  ap.add_argument("--harness", default=str(HARNESS), help="the entry to run (default: my-harness)")
  ap.add_argument("--out", default=str(OUT), help="where output/<task>/ goes (default: output)")
  a = ap.parse_args()
  out = pathlib.Path(a.out).resolve()
  values = {**os.environ, **check.read_env_file(a.env_file)}
  sub, serve_image = await asyncio.to_thread(build_serve_image, pathlib.Path(a.harness).resolve())
  print(f"serve image {serve_image}", flush=True)
  for task in a.tasks:
    try:
      await run_task(task, sub, serve_image, values, a.memory_mb, out)
    except Exception as exc:  # keep going with the next task
      log(task, f"FAILED: {type(exc).__name__}: {exc}")


if __name__ == "__main__":
  asyncio.run(main())
