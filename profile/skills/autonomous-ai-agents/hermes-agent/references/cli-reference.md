# Hermes CLI Reference

Live sources when anything looks stale: `hermes --help`, `hermes <command> --help`,
https://hermes-agent.nousresearch.com/docs/reference/cli-commands

### Global Flags

```
hermes [flags] [command]        (no subcommand = interactive chat)

  --version, -V             Show version
  -z, --oneshot PROMPT      One-shot: print ONLY the final response (for scripts/pipes)
  -m MODEL  --provider P    Model/provider override for this invocation
  -t, --toolsets LIST       Comma-separated toolsets for this invocation
  --resume, -r SESSION      Resume session by ID or title
  --continue, -c [NAME]     Resume by name, or most recent session
  --worktree, -w            Isolated git worktree mode (parallel agents)
  --skills, -s SKILL        Preload skills (comma-separate or repeat)
  --profile, -p NAME        Use a named profile
  --yolo                    Skip dangerous command approval
  --tui / --cli             Force the Ink TUI / classic REPL
  --ignore-rules            Skip AGENTS.md/SOUL.md/memory/skill injection
  --safe-mode               Disable ALL customizations (troubleshooting)
  --pass-session-id         Include session ID in system prompt
```

### Chat

```
hermes chat [flags]
  -q, --query TEXT          Single query, non-interactive
  --image PATH              Attach a local image to a single query
  -Q, --quiet               Suppress banner, spinner, tool previews
  --checkpoints             Enable filesystem checkpoints (/rollback)
  --max-turns N             Cap tool-calling iterations
  --source TAG              Session source tag (default: cli)
```
(plus the global flags above)

### Configuration

```
hermes setup [section]      Wizard (model|tts|terminal|gateway|tools|agent)
hermes model                Interactive model/provider picker
hermes fallback [add|remove|list]  Fallback provider chain
hermes config [show|edit|get|set|unset|path|env-path|check|migrate]
hermes login / logout       OAuth sign-in / clear stored auth
hermes doctor [--fix]       Check dependencies and config
hermes status [--full]      Component summary (--full: every section)
```

### Tools & Skills

```
hermes tools [list|enable NAME|disable NAME]   Per-platform toolsets (curses UI with no args)

hermes skills list|browse|search QUERY|inspect ID
hermes skills install ID    Hub identifier OR a direct https://…/SKILL.md URL
hermes skills config        Enable/disable skills per platform
hermes skills check|update|uninstall|publish PATH
hermes skills tap add REPO  Add a GitHub repo as a skill source
hermes bundles              Skill bundles (one /<name> alias loads several skills)
```

### MCP Servers

```
hermes mcp add NAME (--url or --command) | remove | list | test NAME
hermes mcp catalog | install NAME     Curated catalog install
hermes mcp configure NAME             Toggle tool selection
hermes mcp-serve                      Run Hermes as an MCP server (mcp-serve plugin)
```
Details (transport, tool discovery, catalog): `references/native-mcp.md`.

### Gateway (Messaging Platforms)

```
hermes gateway run|install|start|stop|restart|status|setup
```

20+ platforms: Telegram, Discord, Slack, WhatsApp (Baileys + Business Cloud API), iMessage (Photon — `hermes photon setup`), Signal, Email, SMS, Matrix, Mattermost, Teams, LINE, SimpleX, ntfy, Google Chat, Home Assistant, DingTalk, Feishu, WeCom, Weixin, API Server, Webhooks. Open WebUI connects via the API Server adapter. Most adapters ship under `plugins/platforms/`.
Docs: https://hermes-agent.nousresearch.com/docs/user-guide/messaging/

### Sessions

```
hermes sessions list|browse|rename ID TITLE|delete ID|export OUT|prune|stats
```

### Cron / Webhooks

```
hermes cron list|create SCHED|edit ID|pause|resume|run ID|remove|status
    Schedules: '30m', 'every 2h', '0 9 * * *', ISO timestamp
hermes webhook subscribe NAME|list|remove NAME|test NAME
```
Webhook payloads/routes: `references/webhooks.md`.

### Profiles

```
hermes profile list|create NAME (--clone|--clone-all|--clone-from)|use|show|delete
hermes profile rename A B | alias NAME | export NAME | import FILE
hermes profile migrate-identity A B   Retry a completed rename's session/routing identity migration
hermes profile install SOURCE [--name NAME] [--alias] [--force] [-y]
hermes profile info NAME
hermes profile update NAME [--force-config] [-y]
```

**Version a portable profile distribution:** distinguish profile release version (`distribution.yaml`) from the installed Hermes software version and companion project revision. Check `git status --short` and scoped diffs in both repositories; commit authored skills/configuration and migration documentation explicitly, excluding local credential stores, personal memories, sessions, caches, automatic approval/onboarding state and task outputs. Inspect the manifest, bump its version, and tag the tested profile commit; do not push unless authorized. For a private transfer create a tracked-file snapshot with `git archive --format=tar.gz --prefix=peon-profile/ --output=<archive> <tag-or-commit>` and separately archive the matching companion project commit. Check `git branch -vv`, `git rev-parse HEAD`, and the configured remote tracking ref in the project: a local branch ahead of its remote cannot be reproduced by cloning that remote. For a requested machine transfer without a formal release, use commit-addressed archive filenames, preserve existing archives, and verify archive membership against the tracked source and excluded private-state paths (including `.env`, `auth.json`, `state.db`, memories, sessions, logs and caches); record `sha256sum` for each. Review tracked config/scripts for secrets as well, since path filtering cannot prove their contents safe. Do not conflate a commit-addressed transfer with a new profile version or include unrelated dirty changes. Do not archive the entire live profile or include Git history unnecessarily. If a project vendors upstream files but its tooling requires an independent Git checkout, document how to clone and pin the upstream revision separately on the destination. Supply a README with prerequisites, provider reauthentication, path-independent commands and pinned compatible dependencies.

On the destination, extract the distribution to a separate directory containing `distribution.yaml` and run `hermes profile install ./peon-profile --name peon`, `hermes profile info peon`, `hermes -p peon setup`, `hermes -p peon doctor`, then `hermes -p peon chat`. Separate everyday interactive engineering setup from optional external evaluation: the former needs the profile, approved model credentials and relevant engineering dependencies, not the benchmark kit or Docker; the latter needs the matching project, pinned clean kit checkout, evaluator credentials and resources. Provide both paths when the user asks how to run the harness on another machine. Keep the distribution source separate from the running profile; configure the destination's own credentials. `profile update` refreshes distribution-owned files while preserving user data and ordinarily config; check `--help` before opting into `--force-config` or replacing an existing profile. Report the exact commit/tag/archive paths and uncommitted changes excluded; distinguish verified archive contents from a migration not yet exercised on a second machine.

For a combined private transfer, put both commit-addressed source trees under one package root (`profile/` and `harness/`), with a top-level README and manifest of exact source commits, per-file SHA-256/size, and explicit packaging adjustments. Preserve the live installed profile and independent source repos. Review portable config for machine-specific `command_allowlist` and `onboarding` state; omit those fields from the packaged copy, not the live config. If an upstream evaluator ignores its generated dependency lock, inspect the tested local lock's package sources for secrets/private paths, include it as a separate explicitly identified file, and document copying it into the fresh pinned checkout followed by `uv sync --locked`. Test a fresh extraction, not just the original working tree: set up the independent upstream checkout and dependencies, run both projects' regressions, regenerate the entry and compare its Git tree (not timestamp-dependent commit) with the known candidate. Verify the final archive's exact manifest file set and fingerprints. Keep the external evaluation and actual solver entry separate from the profile even when distributing together; disclose remaining machine-specific paths and untested live provider/installation behavior.

Peon now uses one canonical source repository at `~/projects/peon`: installable `profile/`, external `harness/`, and tracked `ple-kit-uv.lock`. Keep the existing separately installed Hermes home outside that repo. The original `ple-kit/`, local `ple/`, `output/` and `logs/` stay at the repository root and are ignored; do not move historical evidence or stage the upstream dependency. Use `python3 -m harness.tools.ple_eval` and `python3 -m harness.tools.build_peon_candidate` from the source root, `(cd harness && python3 -B -m unittest discover -s tests -q)` for harness tests, and `hermes profile install ./profile --name peon` for a new deployment. Archive one reviewed source commit, not two live directories. Apply authored skill improvements to the canonical source and deliberately propagate them to the installed profile; preserve local credentials, configuration, approval state and prior profile Git history. If moving source paths, test the new layout before implementation, fix CLI default path resolution independently of cwd, and verify old evidence directories and the existing candidate tree remain unchanged.

### Credentials & Pools

```
hermes auth                 Interactive credential manager
hermes auth add [PROVIDER]  Add OAuth or API-key credential (nous, openai-codex, qwen-oauth, …)
hermes auth list|remove P IDX|reset PROVIDER|status
```
Multiple credentials per provider form a pool that rotates automatically and skips exhausted keys.

### Other

```
hermes desktop / gui        Native desktop app
hermes dashboard            Web admin panel + embedded chat (--stop / --status)
hermes proxy                OpenAI-compatible local proxy backed by an OAuth provider
hermes portal               Quick setup / sign in via Nous Portal
hermes kanban <verb>        Multi-agent work-queue board
hermes project              Named multi-folder workspaces (see references/projects-and-folders.md)
hermes skin list|use|set    Switch/tweak skins (see references/themes.md)
hermes pets <verb>          Pet mascots (see references/petdex.md)
hermes memory setup|status|off|reset   Memory provider
hermes secrets bitwarden|onepassword   External secret stores
hermes moa                  Mixture-of-Agents slots
hermes hooks / security / backup / import / checkpoints / console
hermes logs [-f] [errors]   View agent/error logs
hermes send                 One-off message through a gateway platform
hermes pairing / plugins / insights / journey / computer-use
hermes acp                  ACP server (IDE integration)
hermes completion bash|zsh|fish
hermes update / uninstall
```

Plugin- and provider-supplied subcommands (e.g. `hermes photon setup`) only appear once their plugin is installed/active. Importing from OpenClaw, Claude Code, Codex CLI or Cursor (`hermes import-agent <agent>`, plus the older `hermes claw migrate|cleanup`) comes from the `agent-importers` plugin; a fresh `hermes setup` that finds one of those agents offers to install it.

### Where to Find Things

| Looking for... | Location |
|---|---|
| Config options | `hermes config edit` · [Configuration docs](https://hermes-agent.nousresearch.com/docs/user-guide/configuration) |
| Tools / toolsets | `hermes tools list` · [Tools reference](https://hermes-agent.nousresearch.com/docs/reference/tools-reference) |
| Skills catalog | `hermes skills browse` · [Skills catalog](https://hermes-agent.nousresearch.com/docs/reference/skills-catalog) |
| Provider setup | `hermes model` · [Providers guide](https://hermes-agent.nousresearch.com/docs/integrations/providers) |
| Env variables | `hermes config env-path` · [Env vars reference](https://hermes-agent.nousresearch.com/docs/reference/environment-variables) |
| Gateway logs | `~/.hermes/logs/gateway.log` (or `hermes logs`) |
| Sessions | `hermes sessions browse` (reads state.db) |
