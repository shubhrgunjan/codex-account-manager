# cdx · Codex Account Manager

**Run multiple ChatGPT accounts in the same terminal.** Open your personal Codex session with `cdx main`, start work in another tab with `cdx work`, and check both accounts with `cdx status`.

[![Tests](https://github.com/shubhrgunjan/codex-account-manager/actions/workflows/tests.yml/badge.svg)](https://github.com/shubhrgunjan/codex-account-manager/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/shubhrgunjan/codex-account-manager?color=16796a)](https://github.com/shubhrgunjan/codex-account-manager/releases/latest)
[![MIT license](https://img.shields.io/badge/license-MIT-2563eb)](LICENSE)

[Install](#install) · [First login](#first-login) · [Commands](#commands) · [Privacy](#privacy-and-storage) · [Contribute](#contribute)

![Example cdx status dashboard with fictional email addresses, remaining five-hour and weekly limits, and local reset times](docs/dashboard.svg)

Each profile has its own Codex settings, login and session history. You can leave both tabs running while you work. Your original `codex` command keeps working as usual.

## Install

You'll need **Python 3.10+**, a recent [OpenAI Codex CLI](https://developers.openai.com/codex/cli/) on your PATH, and a Linux or macOS shell. On Windows, use a Linux shell in WSL. The CLI needs to support `--no-daemon` and `app-server --stdio`. Live account checks were tested with Codex CLI 0.178.0 on Linux.

The entire manager is [one Python script](cdx) with no third-party Python dependencies. To install the first release, run these commands in a fresh directory.

```sh
git clone --depth 1 --branch v1.0.0 https://github.com/shubhrgunjan/codex-account-manager.git
cd codex-account-manager
mkdir -p "$HOME/.local/bin"
install -m 755 cdx "$HOME/.local/bin/cdx"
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

## Commands

| Command | What it does |
| --- | --- |
| `cdx status` | Shows email, plan, remaining limits and local reset times for every account |
| `cdx status work` | Checks one account |
| `cdx status --no-email` | Hides email addresses when sharing your screen |
| `cdx list` | Lists logins and emails without requesting usage limits |
| `cdx list --no-email` | Runs only the local Codex login checks |
| `cdx add` | Selects the first free number from 2 and starts sign-in |
| `cdx add client` | Creates a named profile and signs in |
| `cdx rename client studio` | Changes the shortcut while keeping the same profile |
| `cdx use work` | Makes `work` the default for future `cdx` launches |
| `cdx work resume --last` | Passes arguments through to Codex under `work` |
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

JSON omits emails unless you request them. Each row includes `name`, `default`, `login`, `plan`, `limits` and `error`. Each usage window includes `used_percent`, `left_percent` and `resets_at` in Unix seconds when available. Check the error field before interpreting empty limits.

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
