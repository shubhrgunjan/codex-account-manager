# cdx · Codex Account Manager

**Run multiple ChatGPT accounts in the same terminal.** Open your personal Codex session with `cdx main`, start work in another tab with `cdx work`, and check both accounts with `cdx status`.

[![Tests](https://github.com/shubhrgunjan/codex-account-manager/actions/workflows/tests.yml/badge.svg)](https://github.com/shubhrgunjan/codex-account-manager/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/shubhrgunjan/codex-account-manager?color=16796a)](https://github.com/shubhrgunjan/codex-account-manager/releases/latest)
[![MIT license](https://img.shields.io/badge/license-MIT-2563eb)](LICENSE)

[Install](#install) · [First login](#first-login) · [Resume chats](#resume-chats) · [Commands](#commands) · [Privacy](#privacy-and-storage) · [Contribute](#contribute)

![Example cdx status dashboard with fictional email addresses, remaining five-hour and weekly limits, and local reset times](docs/dashboard.svg)

Each profile keeps its own login and settings. Type `/resume` in any cdx session to see local conversations across accounts and projects. The picker shows the saved folder next to each chat. Plain `codex` stays unchanged.

## Install

You'll need **Python 3.10+**, a recent [OpenAI Codex CLI](https://developers.openai.com/codex/cli/) on your PATH, and a Linux or macOS shell. On Windows, use a Linux shell in WSL. The CLI needs to support `--no-daemon` and `app-server --stdio`. The shared picker uses the Codex app-server protocol and local history format tested with Codex CLI 0.179.0 on Linux.

The interactive picker uses Python's `websockets` library on a private local Unix socket. Install it in an isolated Python environment with cdx.

```sh
git clone --depth 1 --branch main https://github.com/shubhrgunjan/codex-account-manager.git
cd codex-account-manager
mkdir -p "$HOME/.local/bin"
python3 -m venv "$HOME/.local/share/cdx/venv"
"$HOME/.local/share/cdx/venv/bin/python" -m pip install -r requirements.txt
install -m 755 cdx "$HOME/.local/share/cdx/venv/bin/cdx"
printf '%s\n' '#!/bin/sh' 'exec "$HOME/.local/share/cdx/venv/bin/python" -I "$HOME/.local/share/cdx/venv/bin/cdx" "$@"' > "$HOME/.local/bin/cdx"
chmod 755 "$HOME/.local/bin/cdx"
export PATH="$HOME/.local/bin:$PATH"
cdx --version
```

If you already have a command called `cdx`, choose a different destination filename before installing. If the command disappears in a new tab, add the `export PATH` line to `~/.bashrc` or `~/.zshrc`.

## First login

1. Run `cdx list`. The `main` profile points to your original `~/.codex` directory. Slots `2` through `5` are ready for other accounts.
2. Run `cdx 2`. Choose the intended ChatGPT account in your browser. If the browser selects the wrong account, open the sign-in link in a private window.
3. In another tab, run `cdx status` and check the email for each profile.
4. Give the second login a name with `cdx rename 2 work`. Next time, just run `cdx work`.

Use `cdx main` in one pane and `cdx work` in another. If both sessions are editing the same repository, consider separate Git worktrees. Profile isolation doesn't isolate your working files.

## Resume chats

Start `cdx 2` and type `/resume`. The default view includes saved interactive chats from every local profile and working directory. Search by title and check the folder label before opening a result. Codex keeps the saved conversation directory when resuming. A moved or deleted directory may need to be restored first.

```sh
cdx 3 resume                    # Open the shared picker from the shell
cdx 3 resume SESSION_ID         # Resume directly with profile 3
cdx 3 resume --list             # Print local transcript IDs and paths
CDX_CWD_ONLY=1 cdx 3            # Restrict /resume to the launch directory
CDX_LOCAL_ONLY=1 cdx 3          # Use the original profile-local Codex interface
```

Close the original session before continuing the same chat elsewhere. The picker preserves Codex search, pagination and the separate archive view. Empty sessions, subagents and batch jobs aren't ordinary conversations. Use `--include-non-interactive` for batch jobs. Plain `codex`, explicitly remote sessions and cloud sessions keep their own behavior.

**Sharing and privacy**

- The selected profile supplies the login. Interactive cdx sessions share the original profile's local history index, turn history, goals and writer locks. Settings, credentials, logs and memories stay separate. The directory label is for display only.
- Previously saved JSONL chats outside the shared index are discovered from registered profiles. Accessing a legacy chat can copy its local transcript to the selected profile. The `--list` command scans local files, so it can also show empty recordings. If older copies disagree, cdx stops the copy.
- A transcript can contain prompts, source code and tool output. Continuing a chat can send context to the selected account. Only use profiles where you can share that data. Archiving or deleting a shared thread can affect other profiles. Removing a login does not erase chat history.
- `CDX_LOCAL_ONLY=1` skips sharing for one invocation. It does not undo previously shared history. Restart any already running cdx sessions after upgrading.

## Commands

| Command | What it does |
| --- | --- |
| `cdx status` | Shows email, plan, remaining limits, available resets and local reset times for every account |
| `cdx status work` | Checks one account |
| `cdx status --no-email` | Hides email addresses when sharing your screen |
| `cdx list` | Lists logins and emails without requesting usage limits |
| `cdx list --no-email` | Runs only the local Codex login checks |
| `cdx add` | Selects the first free number from 2 and starts sign-in |
| `cdx add client` | Creates a named profile and signs in |
| `cdx rename client studio` | Changes the shortcut while keeping the same profile |
| `cdx use work` | Makes `work` the default for future `cdx` launches |
| `cdx work resume` | Picks a chat from any profile and directory |
| `cdx work resume --last` | Resumes the latest matching chat as `work` |
| `cdx login work --device-auth` | Starts a device login when browser sign-in is inconvenient |
| `cdx logout work` | Signs out and keeps the shortcut |
| `cdx remove work` | Confirms removal, signs out and keeps local history |
| `cdx help` | Prints command help |

The star marks the default. Removing the default switches back to the original profile. You can rename the original profile, but you can't remove it through cdx. Reusing a removed name creates a fresh profile.

### Read usage in a script

```sh
cdx status --json
cdx status work --json --email
```

**Total resets available** shows how many manual limit resets Codex reports for each account. A zero means none remain. If the account is signed out or Codex omits the count, the dashboard shows `unavailable`. The automatic reset times appear beside each usage window.

JSON includes the account total in `reset_credits` and uses `null` when unavailable. JSON omits emails unless you request them. Each row includes `name`, `default`, `login`, `plan`, `limits` and `error`. Each usage window includes `used_percent`, `left_percent` and `resets_at` in Unix seconds when available. Check the error field before interpreting empty limits.

## Privacy and storage

- **Before sharing output**, use `--no-email` and review your profile names. Never post login links, codes, tokens, or authentication files in issues.
- cdx starts Codex with a separate `CODEX_HOME` per profile. New homes live in `~/.local/share/cdx/accounts/`. The shortcut registry is `~/.local/share/cdx/profiles.json`. The original profile always uses `~/.codex`, even if your shell sets a custom `CODEX_HOME`.
- New profiles use Codex's [file-based credential storage](https://developers.openai.com/codex/auth/). Treat each `auth.json` like a password. Profile directories are private to your OS user, but processes running as that user can still access them.
- cdx asks the local [Codex app server](https://developers.openai.com/codex/app-server/) for identity and limits. Codex handles authentication and contacts its service for live data. cdx has no telemetry service and does not copy credentials between profiles.
- The launcher clears inherited OpenAI and Codex API key variables, `CODEX_ACCESS_TOKEN` and `OPENAI_BASE_URL` for the child process. It's designed for ChatGPT sign-ins.

## Troubleshooting

**Missing limits?** Run `cdx status work` and `cdx work login status`. Check your connection and Codex CLI version. The app-server interface can change. The dashboard shows the windows Codex returns, which can differ across plans. An unavailable reading does not mean you've used your allowance.

**Wrong account?** Close that profile's active sessions, run `cdx logout work`, then `cdx login work`. Check `cdx list` before you resume.

**Uninstalling?** Sign out of any extra accounts you no longer use. Remove the installed `~/.local/bin/cdx` executable. Settings and histories remain on disk.

## Contribute

Bug reports and pull requests are welcome. [Open an issue](https://github.com/shubhrgunjan/codex-account-manager/issues/new) with your OS, Python version, Codex version and a redacted example. For a new feature, include the command you'd like to run and the output you'd expect.

Run the offline test suite with `python3 -m unittest discover -s tests -v`. Tests use a temporary home directory and a fake Codex executable. No ChatGPT login is required.

[MIT licensed](LICENSE). Independent community project. OpenAI does not maintain or endorse cdx.
