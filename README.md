# claude-code-house-rules

**House rules for Claude Code when you run many sessions every day.** Small, stdlib-only Python hooks that came out of real incidents: sessions frozen for hours by a command that never returned, memory entries that silently fell past the part Claude Code loads, a rulebook too long to be read, a single bad screenshot that broke a session for good.

![test run](docs/demo.png)

| Piece | Event | What it does |
|---|---|---|
| `rule_router.py` | SessionStart, UserPromptSubmit | Keeps **one** `RULES.md`; delivers only the sections whose triggers match the prompt, each once per session. `--test` measures hits, misses and false positives of your triggers. |
| `once.py` | wraps any hook | Each paragraph of injected context reaches a session once, even if several hooks repeat it. Skips system-event prompts. Resets after compaction. Blocking exit codes pass through. |
| `memory_nest.py` | Stop | Claude Code loads only the first 200 lines or 25 KB of `MEMORY.md`. Before you hit that, the oldest "Recently added" entries move to `MEMORY-2.md`, with a backup. |
| `memory_recall.py` | UserPromptSubmit | Brings tier-2 memories back when the prompt is about them (keyword scoring, CJK aware), once per session. |
| `no_hang_guard.py` | PreToolUse (Bash) | Denies commands that never return in the foreground: `while true`, unbounded polling loops, `tail -f`, `watch`, `logs -f`, `sleep 900`, ssh without a timeout. Suggests the fix. Override marker is logged. |
| `regex_guard.py` | PreToolUse (Bash) | Warns before greps that backtrack catastrophically on long lines or have no timeout after a pipe. |
| `write_verify.py` | PostToolUse (Bash) | Checks that every `> file`, `>> file`, `tee file` target exists and is not empty, whatever the command echoed. |
| `language_guard.py` | Stop | If the final reply is not in your language (zh, ja, ko, ru, en, ...), asks for a rewrite once. |
| `tools/transcript_repair.py` | manual | Unsticks a session poisoned by an image the API cannot process: strips image payloads and error cards from the transcript, validates every line, keeps a backup. |
| `tools/todo.py` | manual / any session | A shared "remember this for later" inbox. Any session appends with the user's exact words; nobody is woken up. File-locked. |

## Quick start

```bash
git clone https://github.com/tj-nova-labs/claude-code-house-rules
cd claude-code-house-rules
python3 tests/run_tests.py          # 42 checks against recorded good and bad cases
./install.sh --settings             # copies to ~/.claude/house-rules and merges hooks into ~/.claude/settings.json (backup kept)
$EDITOR ~/.claude/house-rules/RULES.md ~/.claude/house-rules/config.json
```

Start a new Claude Code session; run `/hooks` to see them registered. Prefer to wire hooks by hand? Copy from [examples/settings.json](examples/settings.json) and pick only the ones you want: every hook is independent.

## Writing rules

```markdown
## Deploys
<!-- triggers: deploy|release|ship it|rollback -->
- Deploy only through scripts/deploy.sh; it keeps a rollback point.
```

Triggers are case-insensitive regular expressions; `@session-start` sections are delivered at startup and once more after a compaction. Check your triggers with real phrases before trusting them:

```bash
python3 ~/.claude/house-rules/hooks/rule_router.py --test my_phrases.json ~/.claude/house-rules/RULES.md
```

## Two-tier memory layout

`MEMORY.md` keeps a pointer to tier 2 in its first lines, a high-frequency section that is never moved, and a `## Recently added` section that `memory_nest.py` trims oldest-first. `MEMORY-2.md` holds one line per memory. Every memory still lives in its own file; only the index lines move.

## Configuration

`~/.claude/house-rules/config.json` (see [examples/config.json](examples/config.json)): rules file and size budget, override marker, memory file names and sink limits, reply language and threshold, todo file. `HOUSE_RULES_HOME` relocates everything.

## Requirements

Python 3.9+, macOS or Linux (uses `fcntl`; on Windows use WSL). No third-party packages.

## How it compares

[destructive_command_guard](https://github.com/Dicklesworthstone/destructive_command_guard) and [cc-safety-net](https://github.com/kenryu42/cc-safety-net) block destructive commands; [claude-code-japanese-guard](https://github.com/minorun365/claude-code-japanese-guard) does the language check for Japanese; [claude-code-infrastructure-showcase](https://github.com/diet103/claude-code-infrastructure-showcase) shows skill auto-activation. This kit covers a different layer: keeping long-running, many-session setups **responsive** (no hangs), **informed** (rules and memory that actually load) and **recoverable** (transcript repair), with a regression test for every guard.

## License

MIT. 中文说明见 [README.zh-CN.md](README.zh-CN.md).
