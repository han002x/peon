# Troubleshooting

### Voice not working
1. Check `stt.enabled: true` in config.yaml
2. Verify provider: `python -c "import pm; pm.sync_venv(['stt-whisper'], explicit=True)"` or set API key
3. In gateway: `/restart`. In CLI: exit and relaunch.

### Tool not available
1. `hermes tools` — check if toolset is enabled for your platform
2. Some tools need env vars (check `.env`)
3. `/reset` after enabling tools

### Model/provider issues
1. `hermes doctor` — check config and dependencies
2. `hermes auth` — re-authenticate OAuth providers (or `hermes auth add <provider>`)
3. Check `.env` has the right API key
4. **GitHub Copilot** (`copilot` / `copilot-acp`) lives in the `github-copilot` labs plugin (`hermes plugins install github-copilot`); sign in with `hermes auth add copilot` — `gh` CLI logins are not read.

### Changes not taking effect
- **Tools/skills:** `/reset` starts a new session with updated toolset
- **Config changes:** In gateway: `/restart`. In CLI: exit and relaunch.
- **Code changes:** Restart the CLI or gateway process

### web_extract shows a stale page (result caching)
`web_search`/`web_extract` cache results for 20 minutes (PR #94618) — a
repeat fetch of the same URL within the TTL is served from cache, which
can look like "my website changes aren't showing up."

Automatic carveouts (always fetched live, never cached):
- localhost / 127.0.0.1 / `*.local` / `*.localhost` / single-label LAN
  hostnames / private + link-local IP ranges (dev servers, hot-reload
  builds, chat-GUI artifact previews)
- URLs matched by `security.website_blocklist`
- failed responses and keyless-rescue-served responses

Developing a site tested over the PUBLIC internet (Vercel/Netlify
preview, ngrok/cloudflared tunnel, staging domain)? Public DNS isn't
auto-carved-out — list the host in config.yaml:

```yaml
web:
  cache_exempt_hosts:      # always fetched live; effective immediately
    - mysite.vercel.app
    - "*.ngrok-free.app"
    - mysite.dev           # suffix match: also covers preview.mysite.dev
```

Blunt instruments: `web.cache_ttl_minutes: 1` (min) or
`web.cache_enabled: false` disables both caches entirely.

### Skills not showing
1. `hermes skills list` — verify installed
2. `hermes skills config` — check platform enablement
3. Load explicitly: `hermes -s name` (or the skill's own `/<name>` slash command)

### Gateway issues
Check logs first: `read_file` the last page of `~/.hermes/logs/gateway.log` (offset from `total_lines`), or `search_files` it for `[Ff]ailed to send|[Ee]rror` (matches come back oldest first, 50 at a time: for the newest, repeat with `offset` 50, 100, … until a call returns fewer than 50).

Common gateway problems:
- **Gateway dies on SSH logout**: Enable linger: `sudo loginctl enable-linger $USER`
- **Gateway dies on WSL2 close**: WSL2 requires `systemd=true` in `/etc/wsl.conf` for systemd services to work. Without it, gateway falls back to `nohup` (dies when session closes).
- **Gateway crash loop**: Reset the failed state: `systemctl --user reset-failed hermes-gateway`

### Disk cleanup (profile, project, Linux/WSL temporary files)

1. Resolve the explicitly requested project and active profile (`$HERMES_HOME`). If the target is unspecified, ask once. Interpret routine cleanup as removing disposable temporary files, caches, and explicitly requested logs, not deleting project outputs or resetting Hermes.
2. Inventory first: `du -h -d 2 <project> "$HERMES_HOME"`, `df -h <project>`, and `git -C <repo> status --porcelain --untracked-files=normal` for the project, nested repositories and profile if versioned. Inspect ignored directories too (`git status --short --ignored`); ignored outputs, environment files, virtualenvs and datasets are not necessarily disposable. Save the pre-cleanup status for comparison.
3. Build an allowlist of disposable paths after inspecting names, sizes and modification times. Typically start with `$HERMES_HOME/cache/scratch`, stale tool-output/web caches, and project `__pycache__`/test caches outside dependencies and Git metadata. Scratch can contain large abandoned virtualenvs, render directories and package downloads. Measure each top-level scratch entry with `du -sk` and preserve recent entries (e.g. modified within the last hour) and anything used by current tasks. Avoid wiping the entire profile cache: it can contain session-backed artifacts, compressed history, locks, private files and runtime state.
4. Before removal, check active processes and open paths (`lsof` or, on Linux, read `/proc/<pid>/cwd`, `/proc/<pid>/exe` and `/proc/<pid>/fd/*` symlink targets, tolerating permission and process-exit races). Skip candidates with open handles or active task dependencies. An explicit log cleanup can remove inactive standalone logs; truncate confirmed active ordinary application log files in place rather than unlinking them, because writers may otherwise continue writing to an unlinked inode. Preserve session transcripts, state databases, security/audit records, receipts and evaluation artifacts by default. Keep process-result records needed by active sessions.
5. Limit host temporary cleanup to owned, stale, unused files. Inspect `/tmp` and `/var/tmp`, excluding systemd private directories, sockets, daemon locks and active runtime directories. Do not escalate privileges just to clean someone else's temporary files. For size comparisons, use `du -sk -- <project> <profile>` or only readable authorized directories; including protected system temporary trees in a checked subprocess can abort an otherwise valid cleanup before it starts.
6. Run the scoped cleanup with a tool, count successful removals and truncations, record errors and retained entries, then repeat the same `du` measurements and Git status checks. Report actual reclaimed space, removal counts, remaining active/recent files and verified preservation of working-tree status. Do not report that all files were removed if any were intentionally retained; distinguish the actual completed cleanup from directories merely inspected.

### WSL / Docker Desktop physical disk pressure

- Diagnose both layers before cleanup: `df -h / /mnt/c`, `docker system df`, and `docker info`. WSL's virtual filesystem capacity can greatly exceed free physical Windows storage. Use Windows PowerShell (`Get-PSDrive -PSProvider FileSystem`) and inspect VHDX file sizes under `%LOCALAPPDATA%\Docker\wsl` and `%LOCALAPPDATA%\Packages`; for relocated distros inspect `HKCU:\Software\Microsoft\Windows\CurrentVersion\Lxss` BasePath. Size attribution is not proof of the cause of a specific shutdown.
- Report image/build-cache reclaimability separately from named volumes and actual virtual disk size; Docker accounting includes shared layers, and deleting Linux data does not necessarily shrink a VHDX on Windows. Do not add reclaimable numbers blindly or claim physical space recovered without measuring the host again. Avoid blanket volume pruning and deleting virtual disks; named volumes may hold unrelated application databases. Compact or relocate virtual disks only after appropriate backup, shutdown and explicit authorization using supported platform procedures.
- If evaluation resumes after a Docker interruption, verify the Linux CLI and daemon rather than merely the Desktop GUI; `wsl.exe --list --verbose` distinguishes a running Ubuntu distro from a stopped Docker backend. Check actual host headroom before rebuilding cached images.

### Platform-specific issues
- **Discord bot silent**: Must enable **Message Content Intent** in Bot → Privileged Gateway Intents.
- **Slack bot only works in DMs**: Must subscribe to `message.channels` event. Without it, the bot ignores public channels.
- **Windows-specific issues** (`Alt+Enter` newline, WinError 10106, UTF-8 BOM config, line endings): see `references/windows-quirks.md`.

### Auxiliary models not working
If `auxiliary` tasks (vision, compression, session_search) fail silently, the `auto` provider can't find a backend. Either set `OPENROUTER_API_KEY` or `GOOGLE_API_KEY`, or explicitly configure each auxiliary task's provider:
```bash
hermes config set auxiliary.vision.provider <your_provider>
hermes config set auxiliary.vision.model <model_name>
```

### "Reset permissions" / auto-approving everything
See `references/security-privacy.md` — wipe the "Always allow" stores, don't touch yolo mode.

