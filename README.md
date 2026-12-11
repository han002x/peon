# Peon — Hermes engineering harness

One source repository for the engineering profile and the external harness. The installed Hermes home is a deployment, not a second source repository.

```text
peon/
  profile/          # installable Hermes profile, skills and authored config
  harness/          # external developer tools, tests, experiment docs
  ple-kit-uv.lock   # tested dependency lock for the pinned upstream kit
  ple-kit/          # separate upstream checkout; ignored, optional
  ple/              # local gated inputs/evidence; ignored
  output/           # local generated entries, reports and releases; ignored
  logs/             # local logs; ignored
```

`profile/` is the canonical source of engineering skills and verification helpers. `harness/` is the canonical source of evaluation, trace and experiment tooling. The shared journal is `harness/tools/trace_journal.py`. The Hermes-installed profile remains outside this repository (`$HOME/.hermes/profiles/peon` by default), with its own credentials, session history, approvals and local settings. Edit and commit source here; install or update deployed profiles deliberately. Never copy the live Hermes home into a solver entry or into source control.

## Interactive engineering

Install Hermes using its [official documentation](https://hermes-agent.nousresearch.com/docs). From this repository root:

```sh
hermes profile install ./profile --name peon
hermes profile info peon
hermes -p peon setup
hermes -p peon doctor
hermes -p peon chat
```

For an existing `peon` profile, install under a new name to test without risk, or use the documented `profile update` path for a deployment previously installed from this source. Review and back up existing settings before a force replacement. Authenticate on each machine; no credentials or automatic command approvals are distributed. Docker is not required for everyday engineering.

## Optional PLE evaluation

Requires Git, Python 3.12+, uv, Docker, authorized public dev dataset access and eligible model/judge credentials. At least 100 GB actual host storage is recommended. From the repository root, on a fresh machine only:

```sh
git clone https://github.com/google-research/ple.git ple-kit
git -C ple-kit checkout --detach 5cf736f8b6e6f28eea71cae52de0c3bedaa88fa2
cp ple-kit-uv.lock ple-kit/uv.lock
uv tool install harbor==0.20.0 --with websockets
(cd ple-kit && uv sync --locked)
```

The independent upstream checkout is ignored by this repository and must remain clean. Preserve existing local kit config and credentials. See [the evaluation runbook](harness/tools/PLE_EVALUATION.md) for model and judge setup, dataset authentication and live preflight.

Create fresh experimental entries only if their destinations do not already exist:

```sh
python3 -m harness.tools.ple_eval init-baseline --destination output/ple-eval/entries/hermes-neon --model google-cloud/gemini-4-neon
python3 -m harness.tools.build_peon_candidate output/ple-eval/entries/peon-neon-generation-v1
```

The candidate is a controlled *generation-only* intervention, not the entire profile packaged into a PLE entry. Do not ship this repository, external oracle, credentials, previous outputs or evaluator data to the solver. Live paid runs require the actual authorized prerequisites; plan preview does not execute a trial.

## Offline tests

From the repository root (kit and its dependency environment are required for the harness's evaluation tests):

```sh
(cd harness && python3 -B -m unittest discover -s tests -q)
python3 -B -m unittest discover -s profile/skills/engineering/engineering-workflow/scripts -q
python3 -B -m unittest discover -s profile/skills/engineering/engineering-verification/scripts -q
```

For optional trace visualization, see [the debugger](harness/tools/README.md) and [the journal protocol](harness/tools/HARNESS_TRACE_PROTOCOL.md). All generated output and original task evidence stay outside source.

## Releases and maintenance

- One Git revision identifies both source components. `git archive --format=tar.gz --prefix=peon/ --output=/path/to/peon.tar.gz HEAD` produces a portable source release; it excludes the ignored live kit, credentials, data and results. The release includes the pinned kit dependency lock, not its runtime environment. Test fresh extraction with a clean kit checkout.
- The initial profile source was imported from the previous separate profile repository at `4319b801e28ce53d7c077c358b25b2b7c6869b98`, with portable configuration and layout-specific documentation adjustments. Its old history and installed home are preserved but new authored work belongs here.
- Existing task/evidence, output, and independent `ple-kit/` locations did not move during consolidation. Old archived reports still refer to the paths at their creation time. Earlier project paths `tools/`, `tests/`, and `engineering/` have moved under `harness/`; use the commands above.
- Co-locating source does not remove the distinction between the interactive profile and the benchmark adapter. Evaluate additional capabilities as separate, controlled interventions. No live measured improvement or production engineering certification is implied by offline tests.
