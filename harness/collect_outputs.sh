#!/usr/bin/env bash
# Copy each finished task's deliverables from the eval run into output/<task>/results/.
# Usage: collect_outputs.sh [run_dir]   (default: ple-kit/runs/full-dev)
set -euo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
RUN=${1:-$ROOT/ple-kit/runs/full-dev}
for trial in "$RUN"/attempt*/jobs/dev/*__*; do
  [ -d "$trial" ] || continue
  task=$(basename "$trial"); task=${task%__*}
  src="$trial/deliverables"; [ -d "$src" ] && [ -n "$(ls -A "$src")" ] || src="$trial/artifacts"
  [ -d "$src" ] && [ -n "$(ls -A "$src")" ] || { echo "skip $task: no deliverables"; continue; }
  dest="$ROOT/output/$task/results"
  mkdir -p "$dest"
  cp -a "$src"/. "$dest"/
  [ -f "$trial/verifier/grade.json" ] && cp "$trial/verifier/grade.json" "$ROOT/output/$task/grade.json"
  echo "collected $task -> $dest"
done
