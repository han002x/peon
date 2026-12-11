"""External PLE dev evaluation utilities; never imported by a solving agent."""
from __future__ import annotations

import argparse
import io
import json
import math
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[2]
KIT = ROOT / "ple-kit"
STARTER = "sample_submissions/hermes-opus"


def git(path: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(path), *args], text=True).strip()


def init_baseline(kit: Path, destination: Path, model: str) -> None:
    destination = destination.resolve()
    if destination.exists():
        raise ValueError(f"Destination already exists: {destination}")
    revision = git(kit, "rev-parse", "HEAD")
    archive = subprocess.check_output(["git", "-C", str(kit), "archive", f"{revision}:{STARTER}"])
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp) / "entry"
        stage.mkdir()
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(stage, filter="data")
        if model != "google-cloud/claude-opus-5-5":
            config = stage / "submission.yaml"
            text = config.read_text()
            old = "model_api: google-cloud/claude-opus-5-5"
            old_name = "name: hermes-opus"
            if text.count(old) != 1 or text.count(old_name) != 1:
                raise ValueError("Official starter metadata changed; review adapter")
            config.write_text(text.replace(old, f"model_api: {model}").replace(old_name, "name: hermes-neon"))
        git(stage, "init", "-q")
        git(stage, "add", "--all")
        git(stage, "-c", "user.name=PLE baseline", "-c", "user.email=baseline@localhost", "commit", "-qm", f"Official Hermes starter from PLE kit {revision}; model {model}")
        stage.rename(destination)
    print(f"Baseline: {destination}\nKit: {revision}\nEntry: {git(destination, 'rev-parse', 'HEAD')}\nModel: {model}")


def kit_yaml(kit: Path, path: Path) -> dict:
    # Use the pinned kit's YAML dependency, not another installed PyYAML version.
    code = "import json,sys,yaml; print(json.dumps(yaml.safe_load(open(sys.argv[1]))))"
    return json.loads(subprocess.check_output(["uv", "run", "--no-sync", "python", "-c", code, str(path)], cwd=kit, text=True))


def clean_repo(path: Path) -> str:
    if Path(git(path, "rev-parse", "--show-toplevel")).resolve() != path:
        raise ValueError(f"Not the root of a separate Git repository: {path}")
    if git(path, "status", "--porcelain", "--untracked-files=all"):
        raise ValueError(f"Commit or remove working-tree changes before an experiment: {path}")
    return git(path, "rev-parse", "HEAD")


def run_plan(args: argparse.Namespace) -> dict:
    kit, entry, out = (p.resolve() for p in (args.kit, args.entry, args.out))
    if out.exists():
        raise ValueError(f"Run directory already exists: {out}")
    if out.is_relative_to(entry) or entry.is_relative_to(out):
        raise ValueError("Evaluation output must be outside the solving entry")
    kit_rev, entry_rev = clean_repo(kit), clean_repo(entry)
    model = kit_yaml(kit, entry / "submission.yaml")["model_api"]
    eligible = subprocess.check_output(["uv", "run", "--no-sync", "python", "-m", "kit", "models"], cwd=kit, text=True)
    if model not in {line.split()[0] for line in eligible.splitlines() if line.startswith("google-cloud/")}:
        raise ValueError(f"Not a competition model: {model}")
    cards = kit_yaml(kit, kit / "eval/dev_set.yaml")["tasks"]
    allowed = [card["id"] for card in cards]
    tasks = allowed if args.all else args.tasks.split(",")
    if len(set(tasks)) != len(tasks) or not set(tasks) <= set(allowed):
        raise ValueError("Select distinct task IDs from the official public dev set")
    if args.repeat < 1 or args.trials < 1:
        raise ValueError("--repeat and --trials must be positive")
    env_file = args.env_file.resolve() if args.env_file else None
    if env_file and (not env_file.is_file() or env_file.is_relative_to(entry)):
        raise ValueError("Env file must exist outside the solving entry")
    runs = []
    for index in range(1, args.repeat + 1):
        run_dir = out / f"repeat-{index:02d}"
        command = ["uv", "run", "--no-sync", "python", "eval/run.py", str(entry), "--tasks", ",".join(tasks), "--trials", str(args.trials), "--no-export", "--out", str(run_dir)]
        if env_file:
            command += ["--env-file", str(env_file)]
        runs.append({"out": str(run_dir), "argv": command})
    return {"kit": str(kit), "kit_commit": kit_rev, "entry": str(entry), "entry_commit": entry_rev, "model": model, "tasks": tasks, "runs": runs}


def execute_plan(plan: dict, out: Path) -> int:
    if not shutil.which("docker"):
        raise ValueError("Docker CLI is missing; install/enable Docker in WSL before executing")
    subprocess.run(["docker", "info"], check=True, stdout=subprocess.DEVNULL)
    kit = Path(plan["kit"])
    subprocess.run(["uv", "run", "--no-sync", "python", "-m", "kit", "validate", plan["entry"]], cwd=kit, check=True)
    out.mkdir(parents=True, exist_ok=False)
    (out / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    for run in plan["runs"]:
        if clean_repo(kit) != plan["kit_commit"] or clean_repo(Path(plan["entry"])) != plan["entry_commit"]:
            raise ValueError("Kit or entry changed since plan was created")
        result = subprocess.run(run["argv"], cwd=kit)
        if result.returncode:
            print(f"Evaluator stopped with {result.returncode}; inspect {run['out']}", file=sys.stderr)
            return result.returncode
    return 0


def load_result(path: Path) -> dict:
    data = json.loads(path.read_text())
    if data.get("artifacts") is True or not data.get("tasks_repo") or not re.fullmatch(r"[0-9a-f]{40}", data.get("tasks_revision", "")):
        raise ValueError(f"Require a live official run with recorded dataset revision: {path}")
    rows = data["tasks"]
    ids = [row["id"] for row in rows]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError(f"Empty or duplicate task IDs: {path}")
    for row in rows:
        score = row["score"]
        if type(score) not in (int, float) or not math.isfinite(score) or not 0 <= score <= 1 or type(row["measured"]) is not bool or (not row["measured"] and score != 0):
            raise ValueError(f"Invalid score/measurement: {path}: {row['id']}")
    unmeasured = {r["id"] for r in rows if not r["measured"]}
    if set(data["unmeasured"]) != unmeasured or data["complete"] is not (not unmeasured) or not math.isclose(data["score"], statistics.mean(r["score"] for r in rows), rel_tol=0, abs_tol=1.1e-6):
        raise ValueError(f"Inconsistent aggregate result: {path}")
    data["rows"] = {r["id"]: r for r in rows}
    data["path"] = str(path)
    plan_path = path.parent.parent / "plan.json"
    if plan_path.is_file():
        plan = json.loads(plan_path.read_text())
        if str(path.parent) not in [r["out"] for r in plan["runs"]] or data["model"] != plan["model"] or set(ids) != set(plan["tasks"]):
            raise ValueError(f"Results do not match recorded experiment plan: {path}")
        data["kit_commit"] = plan["kit_commit"]
        data["entry_commit"] = plan["entry_commit"]
    return data


def summarize(runs: list[dict], tasks: list[str]) -> dict:
    rows = [run["rows"][task] for run in runs for task in tasks]
    means = [statistics.mean(run["rows"][task]["score"] for task in tasks) for run in runs]
    times = [r["seconds"] for r in rows if isinstance(r.get("seconds"), (float, int))]
    usage = [r["tokens"] for r in rows if r.get("tokens")]
    kinds = {str(r.get("kind", "unknown")) for r in rows}
    return {
        "mean_score": statistics.mean(means),
        "run_scores": means,
        "run_score_stddev": statistics.stdev(means) if len(means) > 1 else None,
        "measured": sum(r["measured"] for r in rows),
        "expected": len(rows),
        "mean_seconds_reported": statistics.mean(times) if times else None,
        "runtime_coverage": len(times),
        "token_coverage": len(usage),
        "reported_token_totals": {key: sum(u.get(key, 0) for u in usage) for key in ("input", "cache", "output")} if usage else None,
        "outcomes": {kind: sum(str(r.get("kind", "unknown")) == kind for r in rows) for kind in sorted(kinds)},
    }


def compare(kit: Path, baseline_paths: list[Path], candidate_paths: list[Path]) -> dict:
    paths = [p.resolve() for p in baseline_paths + candidate_paths]
    if len(baseline_paths) != len(candidate_paths) or len(paths) != len(set(paths)):
        raise ValueError("Use equal numbers of distinct baseline and candidate runs")
    runs = [load_result(p) for p in paths]
    baseline, candidate = runs[:len(baseline_paths)], runs[len(baseline_paths):]
    first = runs[0]
    tasks = sorted(first["rows"])
    keys = ("model", "judge_model", "tasks_repo", "tasks_revision")
    for run in runs:
        for key in keys:
            if not first.get(key) or run[key] != first[key]:
                raise ValueError(f"Comparison mismatch in {key}: {run['path']}")
        if set(run["rows"]) != set(tasks):
            raise ValueError(f"Comparison mismatch in task set: {run['path']}")
    commits = {r.get("kit_commit") for r in runs}
    if len(commits) > 1:
        raise ValueError("Comparison mismatch in recorded evaluator commit (or provenance missing for some runs)")
    for group in (baseline, candidate):
        if len({r.get("entry_commit") for r in group}) > 1:
            raise ValueError("A comparison arm mixes entry commits")
    cards = kit_yaml(kit.resolve(), (kit / "eval/dev_set.yaml").resolve())["tasks"]
    domains = {card["id"]: card["domain"] for card in cards}
    if not set(tasks) <= set(domains):
        raise ValueError("Result contains tasks outside the current public dev catalogue")
    b, c = summarize(baseline, tasks), summarize(candidate, tasks)
    def breakdown(ids: list[str]) -> dict:
        x, y = summarize(baseline, ids), summarize(candidate, ids)
        return {"baseline": x["mean_score"], "candidate": y["mean_score"], "delta": y["mean_score"] - x["mean_score"], "baseline_measured": x["measured"], "candidate_measured": y["measured"], "expected_per_arm": x["expected"]}
    return {
        **{k: first[k] for k in keys},
        "kit_commit": first.get("kit_commit"),
        "baseline_entry_commit": baseline[0].get("entry_commit"),
        "candidate_entry_commit": candidate[0].get("entry_commit"),
        "complete": all(r["complete"] for r in runs),
        "interpretation": "Descriptive paired comparison; unmeasured tasks score zero (lower bound), not evidence of improvement when incomplete. No significance claim.",
        "baseline_files": [r["path"] for r in baseline],
        "candidate_files": [r["path"] for r in candidate],
        "baseline": b, "candidate": c, "delta": c["mean_score"] - b["mean_score"],
        "tasks": [{"id": task, "domain": domains[task], **breakdown([task])} for task in tasks],
        "disciplines": {d: breakdown([t for t in tasks if domains[t] == d]) for d in sorted({domains[t] for t in tasks})},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kit", type=Path, default=KIT)
    sub = parser.add_subparsers(dest="command", required=True)
    baseline = sub.add_parser("init-baseline", help="Create a clean separate Git entry from the pinned official starter")
    baseline.add_argument("--destination", type=Path, required=True)
    baseline.add_argument("--model", choices=["google-cloud/claude-opus-5-5", "google-cloud/gemini-4-neon"], default="google-cloud/claude-opus-5-5")
    run = sub.add_parser("run", help="Plan repeated official dev runs; use --execute to start paid evaluation")
    run.add_argument("entry", type=Path)
    run.add_argument("--out", type=Path, required=True)
    selection = run.add_mutually_exclusive_group(required=True)
    selection.add_argument("--tasks")
    selection.add_argument("--all", action="store_true")
    run.add_argument("--repeat", type=int, default=1)
    run.add_argument("--trials", type=int, default=1)
    run.add_argument("--env-file", type=Path)
    run.add_argument("--execute", action="store_true")
    comparison = sub.add_parser("compare", help="Compare normalized official evaluator results, not local coverage")
    comparison.add_argument("--baseline", type=Path, nargs="+", required=True)
    comparison.add_argument("--candidate", type=Path, nargs="+", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "init-baseline":
            init_baseline(args.kit, args.destination, args.model)
        elif args.command == "run":
            plan = run_plan(args)
            print(json.dumps(plan, indent=2), flush=True)
            if args.execute:
                return execute_plan(plan, args.out.resolve())
        elif args.command == "compare":
            print(json.dumps(compare(args.kit, args.baseline, args.candidate), indent=2))
        return 0
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
