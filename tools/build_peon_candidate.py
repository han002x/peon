"""Build one clean generation-only experiment entry from the official starter."""
import argparse
from pathlib import Path
import shutil
import sys

from tools.ple_eval import KIT, clean_repo, git, init_baseline


def replace_once(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise ValueError(f"Adapter changed: expected one occurrence of {old!r} in {path}")
    path.write_text(text.replace(old, new, 1))


def build(destination):
    destination = destination.resolve()
    clean_repo(KIT.resolve())
    init_baseline(KIT, destination, "google-cloud/gemini-4-neon")
    shutil.copyfile(Path(__file__).with_name("solution_guidance.py"),
                    destination / "solution_guidance.py")
    replace_once(destination / "submission.yaml", "name: hermes-neon",
                 "name: peon-neon-generation-v1")
    replace_once(destination / "serve.py", "    query.write_text(session.instruction)",
                 "    from solution_guidance import make_query\n"
                 "    query.write_text(make_query(session.instruction))")
    git(destination, "add", "submission.yaml", "serve.py", "solution_guidance.py")
    git(destination, "-c", "user.name=PLE candidate", "-c", "user.email=candidate@localhost",
        "commit", "-qm", "Add generic constructive engineering method")
    print(f"Candidate: {destination}\nCommit: {clean_repo(destination)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        build(args.destination)
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
