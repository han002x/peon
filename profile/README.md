# Peon 1.2.0

Hermes profile for civilian physical engineering assistance: requirements, modeling, independent verification, bounded revision and evidence-based workflow evaluation. This is a development profile, **not** a packaged PLE competition entry.

## Install on another machine

1. Install Hermes following https://hermes-agent.nousresearch.com/docs. Linux or WSL 2 is recommended for local engineering tools.
2. Clone or extract the unified Peon source repository. Do not copy the live Hermes home, auth files, memories, caches or prior task outputs.
3. From the repository root, run:

   ```sh
   hermes profile install ./profile --name peon
   hermes profile info peon
   hermes -p peon chat
   ```

   If a Peon profile already exists, use a different name for a parallel installation, or review the documented `hermes profile install --force` / `hermes profile update` options and back up the existing profile first. Keep the distribution source separately from the installed profile.
4. Configure your own provider login using Hermes setup. The shipped configuration selects OpenAI Codex for interactive development; the competition evaluator uses its own separately declared model. Review enabled plugins and local paths, and install any required civilian engineering dependencies on the target machine.

## PLE evaluation

Use the sibling `harness/` directory from the same repository revision. Follow `harness/tools/PLE_EVALUATION.md` from the repository root for new-machine setup. The upstream official PLE kit must be a separate clean Git checkout. The evaluation utility creates isolated official Hermes baseline and experimental entries and uses the official evaluator for local scores. The experimental generation-only entry is not the complete interactive profile. A working Hermes login does not imply Vertex AI or Hugging Face dataset access.

Keep previous answers, grader inputs, private memories, personal credentials and the outer evaluation tools outside the submitted solver entry. Do not package the entire live profile. No official scored baseline is claimed by this release.
