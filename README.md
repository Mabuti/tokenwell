<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logos/tokenwell-dark.svg">
  <img src="docs/logos/tokenwell.svg" alt="Tokenwell" width="610">
</picture>

# Tokenwell

### When one account hits its usage limit, your session doesn't.

Tokenwell pools your Claude (Pro · Max), ChatGPT/Codex, and Anthropic API accounts
into one continuous supply for Claude Code. When an account runs dry, the next one takes
over on the very next request — same session, same context, same terminal. You keep typing.

Tokenwell is open source under the MIT license.

<br>

<table>
<tr>
<td align="center" width="150"><img src="docs/logos/claude.png" height="14" alt=""><br><b>Claude</b><br><sub>Pro · Max</sub></td>
<td align="center" width="150"><img src="docs/logos/openai.png" height="14" alt=""><br><b>ChatGPT</b><br><sub>Codex · Plus · Pro</sub></td>
<td align="center" width="150">🔑<br><b>API keys</b><br><sub>Anthropic · gateways</sub></td>
<td align="center" width="60"><b>→</b></td>
<td align="center" width="260"><b>one Claude Code session</b><br><sub>that never stops</sub></td>
</tr>
</table>

### **You never notice the switch.**

It happens **between requests**, in the background. No logout, no handover, no restarting
the session — the account underneath you changes and nothing else does. Often the
dashboard's activity log is the only place you'll find out it happened.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI](https://github.com/Mabuti/tokenwell/actions/workflows/ci.yml/badge.svg)](https://github.com/Mabuti/tokenwell/actions/workflows/ci.yml)
![Platform](https://img.shields.io/badge/platform-macOS%20%7C%20Linux%20%7C%20Windows-lightgrey)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Backend dependencies](https://img.shields.io/badge/backend%20dependencies-1-brightgreen)
![Tests](https://img.shields.io/badge/tests-815-brightgreen)
![100% local](https://img.shields.io/badge/100%25-local-8A63D2)
[![Support](https://img.shields.io/badge/support-ko--fi-ff5e5b)](https://ko-fi.com/devdock)

<br>

<img src="docs/screenshots/overview.png" alt="Tokenwell dashboard">

</div>

---

## Contents

| | |
|---|---|
| **[Why Tokenwell](#why-tokenwell)** | The problem it removes |
| **[Features](#features)** | What you get |
| **[How it works](#how-it-works)** | The flow, and why nothing leaves your machine |
| **[Install](#install)** | One line |
| **[Installing under WSL](#installing-under-wsl)** | Read this first if that's you |
| **[<img src="docs/logos/claude.png" height="14" alt=""> Add a Claude subscription](#add-a-claude-subscription)** | One command |
| **[<img src="docs/logos/openai.png" height="14" alt=""> Add a ChatGPT / Codex subscription](#add-a-chatgpt--codex-subscription)** | One command |
| **[Add an API key](#add-an-api-key)** | Dashboard only |
| **[Models parity](#which-gpt-model-runs-your-claude-model)** | Which GPT model runs each Claude model |
| **[Usage](#usage)** | Daily driving |
| **[The Claude desktop app](#using-the-claude-desktop-app)** | Route the app through your pool too |
| **[The Codex CLI](#using-the-codex-cli)** | Route it through your pool's ChatGPT/Codex accounts |
| **[Your own app](#calling-the-daemon-from-your-own-app)** | Anything that speaks the Messages API |
| **[The dashboard](#the-dashboard)** | What you can see and control |
| **[ECO](#eco--efficient-context-optimization)** | Fewer tokens for the same work |
| **[HUD - Heads-Up Display](#hud---heads-up-display-macos)** | Your pool at a glance, on macOS |
| **[Notifications](#notifications)** | Know before you run out |
| **[Updates](#updates)** | How new versions reach you |
| **[Command reference](#command-reference)** | Every command |
| **[AGENTS.md](AGENTS.md)** | Setting this up with a coding agent |
| **[Troubleshooting](#troubleshooting)** · **[Security](#security)** · **[Contributing](#contributing)** | The rest |

---

## Why Tokenwell

You're deep in a Claude Code session. Context is loaded, the plan is working — and you hit
your usage limit.

The manual workaround is grim: write yourself a handover note, log out, log into another
account, paste the note back, and hope nothing important got lost.

**Tokenwell removes that moment entirely.** When one account approaches its limit,
the next one takes over on the very next request. Same session, same context, same
terminal. You don't get logged out, you don't get prompted, you don't restart anything.
Often the first you'll know about it is a line in the activity log.

It pools whatever you've got — Claude Pro/Max subscriptions, ChatGPT/Codex subscriptions,
Anthropic API keys, your own gateway — and treats them as one continuous supply.

> Other multi-account tools automate the swap too, but they're CLI-only. There's nowhere
> to *see* what's happening. Tokenwell's control surface is a real dashboard.

---

## Features

|  | |
|---|---|
| 🔄 | **Seamless rotation** — the handover happens between requests. Your session never breaks, never prompts, never restarts. |
| <img src="docs/logos/claude.png" height="14" alt=""><img src="docs/logos/openai.png" height="14" alt=""> | **Mixed pools** — Claude subscriptions, ChatGPT/Codex, and API keys side by side, with a rotation pool for each tool. |
| <img src="docs/logos/openai.png" height="14" alt=""> | **Claude Code, powered by GPT** — a Codex account is translated to and from the Anthropic API shape, with real token-level streaming. Claude Code can't tell. |
| 🎚️ | **[Models parity](#which-gpt-model-runs-your-claude-model)** — you decide which GPT model and reasoning effort each Claude model maps to, and what it costs your Codex quota. |
| 🧠 | **[The 1M context window, through the pool](#the-1m-context-window)** — Claude Code normally drops to 200K behind a proxy; `tw code` gets the million back, and a ChatGPT account in the pool is guarded turn by turn instead of costing you the window. |
| ⚖️ | **[Balanced sessions](#balancing-sessions-and-subagents-across-accounts)** — `tw code --distribute` spreads the main agent and each subagent across accounts, each staying put so its prompt cache stays warm. |
| ⏳ | **[Per-model limits](#when-fable-runs-out-but-the-account-hasnt)** — when a plan's Fable week runs out before the account does, the session can move on instead of failing every Fable request. |
| 🖥️ | **[The Claude desktop app too](#using-the-claude-desktop-app)** — not just the terminal. One command points it at your pool, and `--revert` puts it back. |
| <img src="docs/logos/openai.png" height="14" alt=""> | **[The Codex CLI too](#using-the-codex-cli)** — `tw codex` launches the real Codex CLI routed through your pool's Codex/ChatGPT accounts, never a Claude account. |
| 📊 | **A dashboard you'll actually open** — live usage meters, cost tracking, model split, per-project attribution, activity log, in a terminal-style look that fills any window size. |
| 📈 | **[Stats](#the-dashboard)** — spend and tokens over time as line charts, broken down by model, project and account, plus what each request *asked for* versus what served it. |
| 🌿 | **[ECO](#eco--efficient-context-optimization)** — shortens what tools printed before it is sent, so the same work costs fewer tokens. Off by default; only tool output is ever rewritten. |
| 🎛️ | **[HUD - Heads-Up Display](#hud---heads-up-display-macos)** — a floating macOS dock showing every account's usage at a glance, always on top if you want it. |
| 🔒 | **100% local** — no account, no telemetry, no cloud. Your credentials never leave your machine. |
| ⚙️ | **One command to work** — `tokenwell code` and you're routed. |
| 🔔 | **Notifications** — told before you run out, not after. |
| 🔑 | **OS-native credential storage** — Keychain / Secret Service / DPAPI. Never plaintext on disk. |
| 📦 | **Encrypted export/import** — move your whole setup to another machine safely. |
| 🌍 | **4 languages** — English, Spanish, Romanian, German. |
| 🪶 | **Almost no dependencies** — Python standard library, one library for export encryption, zero frontend build. |

---

## How it works

```
   claude  (or any Anthropic-API client)
      │
      │   ANTHROPIC_BASE_URL=http://127.0.0.1:4317
      ▼
╔═══════════════════════════════════════════════╗
║   Tokenwell daemon — YOUR MACHINE      ║   127.0.0.1 only.
║                                               ║   Not reachable from
║   ┌─────────────────────────────────────┐     ║   your network, let
║   │  Router — picks the account         │     ║   alone the internet.
║   │  sticky until it hits its threshold │     ║
║   └──────────────────┬──────────────────┘     ║
║   ┌──────────────────▼──────────────────┐     ║
║   │  Gateway — swaps in the real        │     ║
║   │  credential for this one request    │     ║
║   └──────────────────┬──────────────────┘     ║
║   ┌──────────────────▼──────────────────┐     ║
║   │  Dashboard  ·  127.0.0.1:4317       │     ║
║   └─────────────────────────────────────┘     ║
╚═══════════════════┬═══════════════════════════╝
                    │  only the request you already meant to make
                    ▼
     api.anthropic.com   ·   ChatGPT/Codex   ·   your own gateway
```

<table>
<tr><td>

**The rotation is invisible to Claude Code.** It sends one request, gets one answer. It is
never told which account served it, never asked to re-authenticate, and never sees a
different endpoint. <img src="docs/logos/claude.png" height="14" alt=""> Claude, <img src="docs/logos/openai.png" height="14" alt=""> ChatGPT/Codex and 🔑 API keys all
arrive as the same Anthropic-shaped response — which is exactly why your session can carry
on through a switch without noticing one happened.

</td></tr>
</table>

### Nothing leaves your computer

This is the part worth being explicit about:

- **No account. No sign-up. No cloud component.** There is no Tokenwell server. It
  cannot phone home, because there is no home.
- **No telemetry, ever.** Usage stats, cost estimates, the activity log, project
  attribution — all of it is written to files in your home directory and read by a
  dashboard served from `127.0.0.1`. None of it is transmitted anywhere.
- **Your credentials never move.** They live in your OS keystore (macOS Keychain, Linux
  Secret Service, Windows DPAPI), never in plaintext on disk, and are attached to a
  request only at the moment it goes to **the provider you configured** — Anthropic,
  OpenAI, or your own gateway.
- **`claude` never sees your real credentials either.** It authenticates to the daemon
  with a local placeholder token. The real credential is substituted server-side and never
  returned to the client.
- **Almost the only outbound traffic is the API call you already intended to make** —
  same destination as without this tool. No quota probing, no keep-warm pings, no
  background chatter. The two exceptions are both ones you can name: a once-a-day
  version check against GitHub's public API, and refreshing an account's own OAuth
  token shortly before it expires, so an account you haven't used in a while doesn't
  quietly need a re-login.

---

## Install

Pick your system, copy the **one line**, paste, done. It installs everything it needs
(even Python, if you don't have it), starts in the background, and opens the dashboard at
**http://127.0.0.1:4317/** — where you add your first account.

**🍎 macOS & 🐧 Linux** — paste into a terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/Mabuti/tokenwell/main/install.sh | bash
```

**Under WSL?** Read [Installing under WSL](#installing-under-wsl) instead of pasting that —
it's the same install, with three things WSL doesn't give you handled in order.

**🪟 Windows** — press **Win + R** (or open **Command Prompt**), paste, press Enter:

```bat
powershell -ExecutionPolicy Bypass -NoProfile -Command "irm https://raw.githubusercontent.com/Mabuti/tokenwell/main/install.ps1 | iex"
```

**🪟 Windows, already in PowerShell?** — paste this shorter version instead:

```powershell
irm https://raw.githubusercontent.com/Mabuti/tokenwell/main/install.ps1 | iex
```

Then run `tokenwell code` and you're routed. On Windows, run the installer from an
**Administrator** PowerShell if you also want it to start automatically at logon;
credentials are stored with Windows DPAPI instead of the Keychain.

> **Which platform is this best on?** Tokenwell is developed and tested on
> **macOS**, so that's the most battle-hardened path. **Windows and Linux are best-effort:**
> every OS-specific piece (credential storage, the background service, the installer) is
> implemented and covered by tests, and it *should* work fine — but it hasn't had the same
> real-world mileage, so treat it as "should be fine, not guaranteed." If anything's off,
> please [open an issue](https://github.com/Mabuti/tokenwell/issues).

Don't want it starting on login? Turn it off in **Settings → Daemon**, or run
`tokenwell uninstall`. It keeps running either way until you stop it.

> **Using an AI agent to set this up?** Point it at
> [`AGENTS.md`](AGENTS.md) — it spells out the install, what's safe, and the
> one step an agent must hand back to you (the browser login).

<details>
<summary>What that command does, and how to install from a clone instead</summary>

<br>

The installer creates an isolated environment at `~/.local/share/tokenwell/`,
links `tokenwell` into `~/.local/bin`, runs `tokenwell doctor`, and
registers the daemon as a login service (`launchd` / `systemd --user` / Task Scheduler).
It touches nothing else, and tells you if `~/.local/bin` isn't on your `PATH`.

If the service can't be registered it falls back to running for this session only, and
says so rather than pretending it succeeded.

Prefer to read it first, or install from a checkout?

```bash
git clone https://github.com/Mabuti/tokenwell.git
cd tokenwell
./install.sh
```

Requires **Python 3.10+**, **git**, and the **`claude`** CLI on your `PATH`.

</details>

### Migrating a legacy install

The legacy product is no longer maintained; Tokenwell is its continuation. Moving across is
designed to keep your accounts signed in (on Windows, read the guide's note on credential
storage first) — follow the step-by-step
[migration guide](docs/migrating-from-claude-unlimited.md). The details behind it:

`install.sh` makes a timestamped copy of a real `~/.claude-unlimited` directory before it runs
the new installer. On POSIX, the daemon migrates the data to `~/.tokenwell` when it first starts
under the new service, renames the database and its WAL files, and leaves a compatibility symlink
at the old path. `install.sh` and `install.ps1` set `TOKENWELL_NO_MIGRATE=1` for their own checks
and install command so a failed install can restore the old service; migration then waits for the
new daemon to start.

On Windows, Tokenwell keeps the legacy `~/.claude-unlimited` directory in use in place; Windows
does not migrate that directory. When both directories exist, the new one wins only when it
contains `config.json` or a database. An empty `~/.tokenwell` is removed and the legacy directory
continues in use; Tokenwell does not merge populated directories. Compatibility launchers remain
available to existing scripts. Installs made with `install.sh` need one reinstall from the
new URL. Editable installs on macOS and Linux should run `./install.sh` from a Tokenwell checkout
rather than `pip install -e .` alone, so the old service is stopped and the backup is made. On
Windows, use the `install.ps1` one-liner; it installs from GitHub, not from a local checkout.

On macOS and Linux, secret-store credentials migrate on read: Tokenwell copies and verifies the
new keystore entry, then deletes the old-name entry only after verification succeeds, so the
directory backup does not include those credentials. On Windows, credentials are DPAPI-encrypted
files inside the data directory and are part of the backup. Migration is forward-only; keep the
installer backup if you may want to roll back.

### Installing under WSL

Under WSL, systemd is off by default, nothing unlocks the login keyring at sign-in, and
`add-account` may not be able to open a browser. The install is the same; these steps
handle those three, in the order they have to happen. Commands are for Ubuntu/Debian.

**Before you start.** Inside WSL:

```bash
sudo apt update && sudo apt install python3 python3-venv git gnome-keyring libsecret-tools
export PATH="$HOME/.local/bin:$PATH"   # the installer's own check needs this on a fresh distro
```

plus the `claude` CLI on your PATH inside WSL — and `codex`, if you'll pool Codex accounts.

**1. Check systemd is on.** The background service is a `systemd --user` unit. Recent
Ubuntu WSL images ship `/etc/wsl.conf` with it already enabled; check, and add this if
it's missing (needs `sudo`):

```ini
[boot]
systemd=true
```

If you had to add it, `wsl --shutdown` from a Windows prompt and reopen. Without it the
installer still runs, but only for that terminal session, and says so.

**2. Install from a checkout**, not the one-liner, so that updating is a `git pull` away:

```bash
git clone https://github.com/Mabuti/tokenwell.git
cd tokenwell
./install.sh
```

If the output says **Install failed** — typically *Failed to connect to user scope bus* —
stop there, even though the installer carries on to its normal closing lines. That means
the service wasn't registered and step 3 has nothing to attach to. Check
`systemctl --user is-system-running`, fix step 1 if it isn't `running`, then
`tokenwell install` before going on.

The dashboard usually won't open by itself under WSL (no `xdg-open` on a stock distro) —
open the printed URL in a Windows browser. `tokenwell doctor` reports
credential-store status in this shell and, when reachable, the daemon's last
cached check; it does not read or display any stored credential. Use
`tokenwell doctor --port N` when the daemon is configured on a non-default port.

**3. Make the keyring unlock itself.** Credentials live in the Linux Secret Service, and
after every reboot the login keyring may be unavailable to a daemon started
outside the user session — the daemon now reports this as a credential-store
error instead of a quota error. A failed request returns HTTP 503 with the
credential-store reason, and `tokenwell doctor` shows the shell and daemon store
status. If the daemon was started outside your session, run `tokenwell restart`
after fixing the keyring (see [Troubleshooting](#troubleshooting)). Follow
[`docs/linux-keyring.md`](docs/linux-keyring.md) end to end: it creates the keyring on
first run, installs the unlock script, the unit that runs it before the daemon, and the
drop-in that re-checks on every daemon start, and shows how to test it short of a reboot.
It needs the daemon installed first, which is why it comes after step 2.

**4. Add your accounts.** `add-account` and `add-codex-account` say they open your
browser; under WSL it may not. If nothing opens, copy the URL the login command prints
into a Windows browser and finish there — `add-account` then asks for the authorization
code in the terminal.

If a "Choose password for new keyring" dialog (or similar) appears when you run
`add-account`, cancel it and go back to step 3 — the keyring doesn't exist yet, and a
password typed into that dialog is one nothing can supply at boot. After your next
reboot, requests can return a credential-store error until the keyring is unlocked.
Unreachable stores are rechecked every 10 seconds and recover within about 10 seconds
after Secret Service responds (see [Troubleshooting](#troubleshooting)).

**Updating:** From a checkout, `git pull` then `./install.sh` again —
`tokenwell restart` on its own only restarts the code that's already installed.
Or let the in-app updater handle it under **Settings → Updates**, which replaces
`~/.local/share/tokenwell/app` instead. Read [Updates](#updates) before touching
that setting.

---

## Add a Claude subscription

<img src="docs/logos/claude.png" height="14" alt=""> **Claude Pro or Max**

```bash
tokenwell add-account
```

Opens your browser, logs into the account, and adds it. That's it — no account IDs to find
or paste.

It logs in through an **isolated session**, so whatever is already signed into `claude` on
your machine is never touched. Run it again for each additional account.

---

## Add a ChatGPT / Codex subscription

<img src="docs/logos/openai.png" height="14" alt=""> **ChatGPT Plus, Pro, or Business — used through Codex**

```bash
tokenwell add-codex-account
```

Same flow, for a ChatGPT/Codex account. Once added, it joins the Codex CLI pool only; it does
not serve Claude Code unless you add it to the Claude Code pool. Codex CLI requests are routed
through this account with OpenAI's protocol, streaming included.

Also isolated: your existing `codex` login is left alone.

The same account also serves the real Codex CLI, routed through the pool with
[`tokenwell codex`](#using-the-codex-cli).

### Purchased credits

A ChatGPT account can hold purchased credits on top of its plan. Tokenwell reads the
balance from the account's own responses and shows it on the profile card, so an account
sitting idle at 100% while you have credits on it is no longer a mystery.

By default those credits are **not** spent: when the plan window runs out the account is
rotated away from and comes back when the window resets, exactly as before. Your plan window
is already paid for; credits are charged per request, and a pool that started spending them
on its own would be a bad surprise. **Settings → ChatGPT credits** turns it
on. While it is on, an account running on credits is marked **On credits** with its balance
on the card, in the table and in the HUD, so you can see what is costing money.

The setting appears only if you have a ChatGPT account in the pool, and affects no Claude
account.

### Which GPT model runs your Claude model

Claude Code asks for a Claude model. When the request lands on a Codex account, something
has to decide which GPT model actually answers — and how hard it thinks. That's the
**parity list** in **Settings → Models parity**, and it's yours to edit:

The two `gpt-6.1-sol` variants are explicit choices: select one in a profile's **Model override**
widget or in a **Settings → Models parity** Codex cell. Neither variant is used unless you
choose it there.

Each model has one base **Any** row (`source_effort: "*"`, also the default when
omitted). Optional override rows use `source_effort: low|medium|high|xhigh|max`
to choose a different Codex target or effort for that requested level. A row stores
`{claude_model, source_effort, model, effort, claude_effort}`. Codex `effort` can be a
fixed level or **Follow Claude Code (same level)** (`follow`). Follow copies an explicit
requested level. When effort is absent, Codex Follow uses this concrete curated table.
This absent-effort default applies only to Codex Follow: **Leave as requested** does
not copy it to the Claude side or inject a Claude effort.

| Claude family | Default Codex target | Curated effort when absent |
|---|---|---|
| Fable | `gpt-6.2-sol` | medium |
| Opus | `gpt-6.1-terra` | high |
| Sonnet | `gpt-6.1-terra` | medium |
| Haiku | `gpt-5.6-luna` | low |

- **Matching:** exact Claude id → dated/undated base id → first matching family group.
  Within that group, an exact requested-effort override wins; otherwise its Any row wins.
  Absent effort uses the Any row. An unmatched model uses its curated fallback from the
  loaded catalogue. The generic `gpt-6.1-terra` / medium fallback is only for ids outside
  that catalogue with no recognized base or family. Per-profile Codex overrides win.
- **First launch with no config → Follow; Reset → Follow; import never writes Follow defaults.**
  First launch with no `config.json` seeds explicit
  follow default rows for the four native tiers: `claude-fable-5-2`, `claude-opus-5-6`,
  `claude-sonnet-5-6`, and `claude-haiku-5-5`, even when catalogue filtering removes
  a tier or no live catalogue is loaded. Follow rows match via base id or family: for example,
  `claude-fable-5-2-20260101` matches the `claude-fable-5-2` Follow row through its
  base id and follows incoming effort. Two curated cases differ: **a Follow row with
  no effort sent** uses the model's curated effort; **no matching row at all**, such
  as `claude-mythos-5-1`, uses a fixed curated target, does not follow incoming effort,
  and does not appear on the grid until you add a row.
  Existing files with absent parity, `{}`, or `[]` resolve to concrete curated rows
  at read time, with no rewrite and no following of incoming effort: one fixed effort
  per family head. Existing explicit rows keep their model and effort, with two
  one-time exceptions applied the first time the settings are loaded after upgrading:
  - a saved target of the retired `gpt-5.6-terra` becomes `gpt-6.1-terra`, and a saved
    target of `gpt-5.6-sol` becomes `gpt-6.2-sol`;
  - a saved row for a previous Claude tier id moves to the current one:
    `claude-fable-5-1` to `claude-fable-5-2`, `claude-opus-5-5` to `claude-opus-5-6`,
    `claude-sonnet-5` to `claude-sonnet-5-6`, and `claude-haiku-4-5` to `claude-haiku-5-5`.
    A tier is left as saved when a row for the new id already exists, or when the old
    tier was saved under more than one id (for example a bare and a dated id), so no
    two rows are merged.
  Each rewrite is saved and recorded once in the activity log. A per-profile model
  override is not rewritten; a retired one is redirected to its successor when used.
  **Import:** missing, `null`, `{}`, or `[]` parity on a new machine writes fixed
  curated efforts. Explicit empty/null parity also writes fixed curated efforts on
  an existing config. An import without the key
  into an existing config leaves its parity table alone.
  **Reset to defaults** confirms changed and disappearing model IDs and their Codex
  and Claude efforts, then writes the explicit follow list, replacing saved rows and
  unsaved edits; it never writes `[]`.
- **Edit up to 64 rows.** Add models or per-effort overrides, then **Save**. Removing a base
  row also removes its overrides. The read-only **Effective mapping** grid shows each
  saved model × requested effort, matched rule, resolved target and effort, and Claude
  clamping/suppression before profile overrides or backend retries.
- **Only base rows supply `/model` picker labels.** Effort overrides route individual levels,
  not extra models. Claude Code can relabel its four standard tiers; extra Claude models
  remain usable by id but may not appear in the picker. Restart `tw code` to refresh it.
- **Claude effort** controls Claude-served requests (`output_config.effort`); **Leave as
  requested** preserves Claude Code's choice. Unsupported models suppress injection and
  supported models clamp where needed. Codex follow sends the same level first; only a
  backend 400 rejection makes the bridge step down to a supported level.
- **Nothing maps to `gpt-6-astra` out of the box.** Claude Code picks Fable on its own for
  ordinary work, so making Fable the flagship's row meant spending top-tier Codex quota you
  never asked for. It's still in the dropdown — one edit away — just not a default.
- **Dropdowns list the priciest/most-capable first**, drawn live from the model catalogue.
- **Names and prices are live.** The lineup comes from the model catalogue refreshed at each
  session launch, so `gpt-6-astra` / Fable 5.1 show up without a release.

**Effort is the expensive dial, not model size.** A Codex plan's quota is spent on
reasoning tokens produced, multiplied by the model's tier. Turning a row up to `high` costs
noticeably more of your weekly allowance than leaving it at `medium`, and the cheapest
setting of all is **`none`**, which turns reasoning off: the model answers straight away and
produces zero reasoning tokens. Good for mechanical work, worse for anything that needs
thinking through. That's measured behaviour, not a guess — see
[`docs/adr/0007-codex-quota-is-driven-by-reasoning-not-context.md`](docs/adr/0007-codex-quota-is-driven-by-reasoning-not-context.md).

Model and effort pins are separate. A profile’s model pin replaces only the mapped
model; its effort pin replaces only the mapped effort. Effort **Automatic** uses the
matched parity row, including Follow Claude Code and effort overrides. You can pin
one account’s model while letting its effort follow the list.

> **Picker limitation:** Claude Code's `/model` picker can relabel at most its four standard
> tiers (Fable, Opus, Sonnet, Haiku). Extra rows you add are still served and usable by id
> (`/model <id>` or `--model <id>`), but may not appear in the picker itself.

The Opus and Sonnet picker slots retain Tokenwell's `[1m]` suffix, while the Fable and Haiku
slots stay bare. Claude Code 2.1.358 was measured sending the bare tier ids on the wire and
no longer sending the context-1m beta, even for the earlier Opus 5.5 `[1m]` id. The suffix is
kept for compatibility with the previously measured picker behavior; it does not establish a
1M request window in that release. When a Codex account serves a request, the GPT model's own
context window applies instead, and a session that has grown past that window errors rather
than compacting. If a session needs a larger window, pin it to a Claude profile
(`tw code --profile <name>`) rather than leaving it on rotation.

---

## Add an API key

🔑 **Anthropic API keys and Anthropic-compatible gateways**

API keys are added **in the dashboard**, not the CLI — open
**http://127.0.0.1:4317/** → **Add profile**.

That's deliberate. Anything with a form (base URL, auth mode, default model, force model,
budget cap, token threshold) belongs somewhere you can see and edit it, not behind flags you
have to remember. The same goes for everything else about an account: rotation-pool membership and order,
thresholds, enabling, disabling, and removal are managed in the dashboard.

Works with Anthropic API keys and any Anthropic-compatible gateway — including a **local
model server** that speaks the Anthropic Messages API (an MLX server, LM Studio, and others):
the Base URL may be `http://` when it points at your own machine or LAN (`localhost`,
`127.0.0.1`, `192.168.x.x`, `10.x.x.x`); anything else must be `https://`. This applies to
API-key profiles only — a Codex profile's Base URL is always `https://`.

Two optional model fields decide what the endpoint is asked for:

- **Force model** — every request to this profile uses exactly this model, whatever Claude
  Code asked for. This is how you say "always Qwen3-Coder" for a local server.
- **Default model** — used when the endpoint refuses the model a request asked for. With
  Force model also set, it is the fallback for when the **forced** model is refused.

If both are filled, the forced model is always sent first; the default is used only if the
endpoint refuses the forced one. A refusal is remembered for that profile, so later requests
go straight to the model that works. A "prompt is too long" error is never mistaken for a
refused model.

---

## Usage

### Start working

```bash
tokenwell code
```

Starts the daemon if it isn't running and launches `claude` routed through your pool. With
more than one enabled account Claude Code can use, it offers a picker unless the Claude pool
strategy is Rotate, which skips the picker and assigns new branches in pool order. Both launchers
display pool members first, then enabled accounts of a supported kind outside that tool's pool;
`tw code` counts those out-of-pool accounts when deciding whether to show its picker, while `tw codex`
shows its picker only when more than one enabled Codex account is in its pool. If the live
pool check says no account can serve, the launcher prints per-account reasons and exits 1. If the
one-second live-status read fails, launch proceeds and the gateway applies pool rules. A `--profile`/`--account` pin and an `--accounts` list are checked before
launch only for account existence, enabled state, and kind. Live usability and cooldown are
handled after launch by the gateway. Both override forms can use accounts outside the pool.

> **Tip:** Use `tw` for commands, or `tokenwell` when you prefer the full command name.

```bash
tokenwell code --profile "Personal Max"   # pin this session to one account
tokenwell code --distribute               # use Rotate for this session
tokenwell code --model opus               # any extra args pass through to claude
```

The dashboard URL stays in Claude Code's status line while you work.

### What rotation actually does

In **Settings → Routing → Rotation pools**, choose accounts separately for each tool and drag them into
priority order. **Fill first** uses the first available account until it is used up, then moves
to the next. **Rotate** assigns each new branch or Codex CLI session to the next available account in pool order, continuing after the last assignment and wrapping. Claude Code subagents are separate branches, so their assignments advance the same cursor too. Each account stays in
use until its switch threshold or quota requires a move. A brief rate-limit blip never causes
a switch. `tokenwell code --accounts <name1,name2>` and `tokenwell codex --accounts
<name1,name2>` select an explicit comma-separated ordered set for one launch. When a live pool check finds no usable account, the launcher exits 1 unless pinned or using `--accounts`; if the one-second live-status read fails, launch proceeds and the gateway applies pool rules. Take over may select any enabled account of a kind the tool can use, in the pool or not, and is per tool. The automatic idle return does not end Take over.

New OAuth and API accounts join the end of the Claude Code pool; new Codex accounts join the
end of the Codex CLI pool only, and do not serve Claude Code unless added to its pool. An `--accounts` session uses that tool pool's strategy over only its
own ordered account list.

When every account in a pool is used up, the response says, for example, *Every account in the
Codex CLI rotation pool is used up. The first one is available again at 14:05.* The response
includes `Retry-After` with the seconds until the soonest reset when that deadline is known. An
empty pool names the tool and explains why each enabled account cannot serve. Disabling or re-enabling an account does not change its pool
membership. Upgrading backs up the existing configuration as
`config.json.bak-pre-rotation-pools-*` before saving the migration. Every previously automatic
Codex account is copied into both the Claude Code pool (for Claude Code through the bridge) and
the Codex CLI pool. Previously automatic OAuth and API accounts enter the Claude Code pool;
manual accounts enter neither pool. The old distribute setting migrates to Rotate, which assigns
new branches round-robin in pool order rather than by least-loaded selection; Claude Code
subagents advance that cursor too, while Codex advances once per new CLI session. Codex starts
with Fill first.

**Coming back.** Once it has switched, Claude Code stays on the new account for as long as that
account works — even after your first-choice one refills. That is on purpose: moving back
throws away a warm prompt cache, and with session pinning it would move agents that are
mid-task. If you would rather it came back, **Settings → Routing → "Go back for Claude Code when your first-choice account is free"** does exactly that only after its pool has been idle for ten minutes, so no session is moved mid-task. Take over remains active until replaced with another Take over or its account stops being usable. A pinned branch keeps its own account until that account stops serving it.

### Keeping usage numbers fresh

Usage normally arrives with real responses, so an account nobody has used lately would show
a stale number or *not yet observed*. While you're active — sending requests through Claude
Unlimited or using the dashboard — each Claude and ChatGPT-subscription account's usage is
read every **5–10 minutes** from the provider's own read-only usage endpoint (the one Claude
Code's `/usage` and the Codex CLI read). No messages are sent.

- **Pauses after 30 minutes idle**, and resumes the moment you're back.
- **Skips an account that real traffic just refreshed.**
- **Backs off hard.** A rate limit waits at least 15 minutes (or the provider's
  `Retry-After`), doubling up to 6 hours, and pauses that whole provider. A refused
  credential waits hours and never marks the account broken. Backoff survives restarts.
- API-key profiles are skipped — they have no subscription windows to read.
- **Per-model limits.** A Claude account can have a weekly limit for one model on top of its
  overall windows — Fable, for example, which can run out while the account still looks
  healthy. The same read picks these up; they show as an extra bar (*Fable weekly*) on the
  profile card and in its details, beside the account name in the Profiles table, and as a
  third meter in the widget's detail card — and a profile can be set to **leave when its
  Fable week is spent** (see below).

Turn it off in **Settings → Daemon → Keep usage up to date**.

### When Fable runs out but the account hasn't

A plan can put a single model on its own weekly clock. You can burn through your Fable week
while the account's 5h and overall weekly windows still look healthy — and then every Fable
request fails on an account the pool has every reason to think is fine.

Each profile has a switch for it: **"Leave this profile when its Fable limit is spent"**, in
the profile's details (and in the Add-profile form). **Off by default.**

- **Off**: the account keeps serving exactly as it always has. Fable requests get the
  provider's own limit error; every other model keeps working on that account.
- **On**: the moment the account's Fable weekly limit is spent, the **whole session moves** to
  another account — every model, not just Fable requests — and rotation skips the account
  until the limit resets or a fresh usage read shows room. Nothing about the account's own
  state changes: it is not marked exhausted, because it isn't.

**Settings → Session routing → "Switch every profile when its Fable limit is spent"** turns
the switch on for every profile at once (off by default). While it is off, each profile's own
switch decides.

Whichever way it is set:

- A **pinned session** (`tw code --profile`) and a standing **Take over** are honoured: you
  named an account, so you get it, and the provider's own limit error with it. One line in
  Activity says why.
- A **pinned branch** moves for good rather than being diverted once, so its prompt cache
  follows the work — and only once another account can actually take it.
- If **no** other account can take the session, it stays where it is and you get the
  provider's real error — we don't invent a local one.

**ChatGPT accounts are covered too**, with the difference the two providers force on us.
Anthropic tells us a *percentage* per model ("Fable, 43% of your week"), so a Claude account
counts as spent when that crosses its switch threshold. OpenAI only tells us *whether* a model
is usable right now — there is no percentage anywhere in what it reports — so a ChatGPT
account counts as spent when the GPT model your Fable maps to is reported unavailable, and
comes back when the provider says it has returned. Same behaviour, coarser signal, because that
is all the provider gives.

API-key profiles report no per-model limits at all; the switch is hidden for them and they
route exactly as they always have.

### The 1M context window

Several Claude models hold a million tokens: **Sonnet 5**, **Opus 4.7 / 4.8 / 5 / 5.5**, **Fable 5
and 5.1**, **Mythos 5 and 5.1**. Claude Code only uses that window when it is talking
straight to `api.anthropic.com`. Pointed anywhere else — including this daemon on your own
machine — it falls back to **200K**, because it has no way to tell what is on the other end
of that address.

For a Claude or Anthropic-API account that caution is unnecessary: the daemon relays to
Anthropic with your own credential, so the full window really is there. Tokenwell says
so on your behalf, and you get the million back:

| Model | `tw code`, before | `tw code`, now |
|---|---|---|
| Opus 5 | 200,000 | **1,000,000** |
| Sonnet 5 | 200,000 | **1,000,000** |

**A ChatGPT/Codex account in the pool no longer costs you the window.** The certain effect of
the two `gpt-6.1-sol` choices is simple: the 500K subscription choice keeps a long
conversation on the account until about **443K estimated input tokens**, while the 272K cap
rotates at about **226K estimated input tokens**. On ChatGPT-subscription profiles, ordinary
GPT/Codex models have about **272K**
windows, so the daemon sizes every turn before routing it: ordinary GPT/Codex models take turns up
to about 226K estimated input tokens after the same headroom and reply/reasoning reserve documented
in ADR 0009, and longer
turns go to a Claude account. The capped choice aims to keep requests under OpenAI's 272K
long-context threshold, but the estimate cannot see replayed reasoning, so that is a target,
not a guarantee; long conversations move to another account sooner. OpenAI's published API
pricing bills prompts over 272K input tokens at 2× input and 1.5× output for the whole request,
so long turns can cost more. On a ChatGPT subscription, the quota meter has been observed to
track reasoning output rather than input size (docs/adr/0007), so subscription cost of long input
is unmeasured; the certain effect is rotation around **443K versus 226K** estimated input tokens.
API-key profiles use each model's published API window; the per-profile guard line shows the actual
budget.
On an API-key profile there is no published API window for the 500K model yet, so that id uses an
assumed 272K window, yielding about 226K estimated input tokens after the guard reserve. The
`gpt-6.1-sol-272k` alias (the **GPT-6.1 Sol (272K cap)** choice in a profile's **Model override**
widget or the **Settings → Models parity** Codex cell) is an explicit cap on every profile kind and
is translated to
`gpt-6.1-sol` before it reaches OpenAI.

When no account that may take the request can hold it — say the Claude accounts are out of
capacity and a 400K conversation arrives — the daemon answers exactly the "prompt is too long"
error Claude Code reacts to, and Claude Code compacts and carries on. The one visible sign of
this in a mixed pool is a compaction that comes earlier than it would on Claude accounts alone.

The rules the guard follows: an explicit choice — `tw code --profile <ChatGPT account>` or
**Take over** — is honoured and never substituted, but an oversized turn gets that same
"prompt is too long" instead of being sent to fail. A branch pinned to a ChatGPT account whose
conversation outgrew it moves to a Claude account and stays there. A profile marked "Forced in
subagents" falls back to normal balancing for a subagent whose conversation it cannot hold. A
GPT window this build cannot verify is assumed at 272K and said so, in the Activity log and in
Settings — never excluded on a guess.

**Auto is the cautious alternative** — it stays quiet when it cannot be sure: when only ChatGPT/Codex accounts can take the
session (on ChatGPT-subscription profiles, ordinary GPT/Codex models are about 272K; only a
user-selected 500K gpt-6.1-sol on a
ChatGPT-subscription profile budgets past that, while an API-key profile for this model uses an
assumed 272K window and yields about 226K estimated input tokens after the guard reserve), when an
API profile points somewhere other than Anthropic, or when your Claude Code version has not
been checked for it. The launch prints why, and Settings shows the same verdict together with
each ChatGPT account's window.

**Settings → 1M context window** has four choices: **Force 1M** (the default), **Auto**,
**Claude Code default** and **Prefer 200K**. Force 1M sets the window on every
session whatever the route — a ChatGPT-only pool, a pinned ChatGPT account, an API profile
pointing elsewhere, even an unverified Claude Code version. The capacity guard stays on under
it, it cannot enlarge a model that is not natively 1M (Sonnet 4.6 and Haiku 4.5 stay at 200K),
and a backend you pointed it at may reject what the client now sends — a local model server
with a small window, for instance, answers "prompt too long" once a conversation outgrows it.
Pick **Auto** if your pool routes a lot of traffic to backends smaller than 1M. Your own
`CLAUDE_CODE_DISABLE_1M_CONTEXT` always wins over all four.

A bigger window is not a bigger quota. It does not buy you more usage — it means a long
session compacts far less often, which is usually what you actually wanted.

### Balancing sessions and subagents across accounts

A Claude Code session isn't one caller: the main agent and every subagent it spawns send
their own requests, and Claude Code labels each one. Tokenwell can route them
separately.

**Rotate** assigns each new Claude Code branch (including subagents) or Codex CLI session the next available account in saved pool order, continuing after the last assignment and wrapping at the end. Existing branches keep their account while it can serve, preserving its prompt cache. **`code --distribute`** enables Rotate for that Claude Code session.
The Rotate position lives in daemon memory, so a daemon restart starts again at the first account.

> **Balancing happens when an agent starts.** A branch keeps its account while it can serve. It
> moves when its account reaches its switch threshold or a usage limit, becomes unavailable
> (turned off, cooling down, or needing re-auth), has had no new request for an hour, or returns
> a transient 429 and another account can take it.
> An open response counts in **Agents: N** and protects its branch entry from pin-cap eviction
> until the client disconnects, the body is closed/finalized, or the transport raises, even when
> silent. It does not refresh the one-hour routing-pin retention: after that hour, a next request
> may move the branch while the response is still open, and that response keeps counting on its
> original account until it closes. While an old response is still open after a move, both the
> old and new pins count, so the sum of **Agents: N** can briefly exceed the number of branches.
> Rotate follows the saved pool order, not usage or agent counts.

While agents are spread out, each profile on the dashboard shows how many Claude Code
main agents and subagents, plus any app session that sends `x-tokenwell-session`,
were active in the last 5 minutes (**Agents: N**), and every agent moved off an unavailable
account is logged in Activity. Codex CLI sessions are outside this count.

**Settings → Routing → Rotation pools → Rotate** makes ordered rotation the default for each new
Claude Code branch or Codex CLI session in that tool. `tokenwell code --distribute` enables the same Rotate strategy for one Claude Code
session. Existing branches keep their assigned account while it can serve.

**Forced in subagents** is a per-account switch — on the Profiles list, in each profile's
⋮ menu or its edit modal. Turn it on for one account and every subagent, in every session,
goes to it — while the main agent keeps rotating normally. That's how you run, say, a
Claude model as the orchestrator with all its subagents on a Codex/GPT account, or on a
local model. Only one account can hold it at a time, and if that account is exhausted or
disabled, subagents fall back to available pool members rather than failing. The forced
account works even when it is not in the Claude Code rotation pool.

It also works **inside a pinned session**: `tw code --profile "Second account"` keeps the main
agent on that account, and its subagents go to the account marked Forced in subagents. There,
both are held strictly — nothing is rerouted; if the subagents' account cannot serve, their
requests fail instead of moving. A *disabled* holder counts as none: the subagents then
follow the pin, like the main agent. If the account holding it is
disabled, turning it on elsewhere simply moves it; an enabled holder has to be switched off
first.

Which one wins, in order:

| How | What happens |
|---|---|
| `tw code --profile <name>` | That terminal's main agent uses that account, never rotated. Its subagents do too — unless a profile is marked "Force in subagents", in which case they go there, just as strictly. |
| `tw code --accounts <name1,name2>` | Restricts that launch to this ordered list; existence, enabled state, and kind are checked before launch, while live usability is handled after launch. |
| "Force in subagents" on a profile | Every subagent goes there; the main agent rotates normally (or stays pinned, with `--profile`). |
| `tw code --distribute` | Enables Rotate for that Claude Code session. Each new branch, including subagents, takes the next available account in saved pool order, continuing after the last assignment and wrapping. Existing branches keep their account while it can serve. |
| Settings → Routing → Rotation pools → Rotate | Applies ordered assignment to each new Claude Code branch (including subagents) or Codex CLI session for the selected tool. |
| *nothing set (default)* | Normal routing follows the tool's pool strategy: Fill first stays on the first available account; Rotate assigns each new Claude Code branch (including subagents) or Codex CLI session to the next available account in pool order. |

### Using the Claude desktop app

The desktop app can send its inference through your pool too, not just the
terminal:

```bash
tokenwell desktop
```

It creates an inference profile named **Tokenwell** in the app, points it
at the local daemon, makes it active, and starts the app. Any inference profiles
you already have are left alone.

> **This restarts the Claude desktop app.** If it is running, the command asks
> it to quit, waits for it to close, and reopens it afterwards. **Save anything
> you are working on first.** The app rewrites its own settings as it exits, so
> it has to be fully stopped before its configuration can be changed — a
> half-quit app would overwrite the new settings on its way out. If it will not
> quit (a dialog, unsaved work), the command stops and changes nothing rather
> than writing settings that are about to be clobbered.

**Undoing it.** Everything the command changes is backed up before the first
write, and:

```bash
tokenwell desktop --revert
```

restores it. Quit the app before reverting too, for the same reason. The
inference profile named *Tokenwell* stays in the app's list — remove it
there if you no longer want it.

Three things worth knowing:

- The app calls this **third-party inference mode**, and it runs from a separate
  app profile with its own session — so you may be asked to sign in again. Your
  normal Claude setup is unaffected.
- The app's **own chat still talks to claude.ai** and is not routed through the
  pool. Only Claude Code sessions inside the app are.
- **Add an enabled account to the Claude Code rotation pool first.** Otherwise the app's "Test connection"
  fails with *No account in the Claude Code rotation pool can serve right now*, which looks like a configuration
  error but isn't.

This is the only command that writes outside `~/.tokenwell/` and
`~/.local/share/tokenwell/`; it touches
`~/Library/Application Support/Claude*`, and only when you run it. macOS only
for now. The Help page in the dashboard also documents the manual route, if you
would rather set it up in the app yourself.

### Using the Codex CLI

Not just Claude Code — the real **Codex CLI** can run through the pool too:

```bash
tokenwell codex
```

Starts the daemon if it isn't running, then launches `codex` with its own model provider
pointed at the pool, so Codex sessions are served by your enabled ChatGPT/Codex accounts —
never by a Claude account.

**Before you run it:**
- At least one enabled Codex/ChatGPT account — add one with
  [`tokenwell add-codex-account`](#add-a-chatgpt--codex-subscription), or enable one
  in the dashboard.
- The Codex CLI (`codex`) itself installed and on `PATH`. Without it, `tw codex` stops before
  starting anything: *"Codex CLI (`codex`) not found on PATH. Install it first:
  https://github.com/openai/codex"*.

```bash
tokenwell codex --account "Personal ChatGPT"        # pin this session to one account
tokenwell codex exec "list the files in this repo"  # codex's own `exec`, unmodified
```

With more than one enabled Codex account in the Codex CLI pool, it asks which to use. The menu lists Codex pool members first,
then enabled Codex accounts outside that pool; `--account <name-or-id>` skips the prompt. Accounts outside the pool appear in the menu but do not count toward showing it.

**`--port`, `--account`, `--accounts`, and `-h`/`--help` are `tw`'s own, and only right after `codex`.** They're
read only in the run of tokens immediately following `codex`, before any other argument — so
`tw codex -h` or `tw codex --help` shows `tw`'s own help for the `codex` command, not the real
Codex CLI's; use `tw codex -- --help` to reach Codex's own `--help` instead. From the first
other argument on, everything is handed to the real `codex` verbatim and in order — including
Codex's own `-p`/`--profile`, and a `--port` or `--account` meant for Codex itself
(`tw codex exec --port 9` hands `--port 9` to `codex`, not to `tw`). A `--` right after `tw`'s
own options is dropped rather than passed through.

`--no-launcher-args` is for scripted, locked-down callers. On either `tw code` or `tw codex`, it launches only the configured executable and drops the extra arguments configured under **Settings → Launch commands**; your arguments remain, and `tw codex` keeps its pool-routing overrides.

**Routing, not reconfiguration.** `tw codex` points Codex at the pool with `-c
model_providers.*` overrides on the command line only — it never writes to
`~/.codex/config.toml` or anywhere under `CODEX_HOME`. tw writes nothing to Codex's own
configuration; the overrides last only for that one `codex` process.

**Account choice.** Each Codex session stays on the account that served it until that account
runs out, needs re-authentication, is disabled, or is cooling down. A Codex session never moves Claude
Code's own rotation — the two are routed independently, even when they draw from the same
pool — and a Claude account can never serve a Codex session: only your codex-kind (ChatGPT/
Codex) accounts do.

### Your project setup is untouched

`tokenwell code` runs the same `claude` binary in the same directory. Your
`CLAUDE.md`, `.claude/` settings, skills, subagents, memory, and session history all
behave exactly as they normally do. The only thing that changes is which account serves
the request.

Your project's `.claude/settings.json` is used as-is — permissions, allow lists, hooks,
everything. The one exception is its `env` block: if it pins `ANTHROPIC_BASE_URL` or
`ANTHROPIC_AUTH_TOKEN`, Claude Code applies that **on top of** the routing set up for you,
and every request would go to whatever that file names, with whatever credential it
carries, never reaching your pool. Those two keys are reasserted for the session, and it
says so when it happens. Nothing else in `env` is touched, and no file is modified.

> One other difference: because the daemon authenticates you with its own local token,
> claude.ai-hosted connectors are disabled for that session. Locally-configured MCP
> servers are unaffected.

The same holds for `tokenwell codex`: it points the real Codex CLI at the pool with
command-line overrides only, and never edits `~/.codex/config.toml` or anything else under
`CODEX_HOME` itself — Codex's own writes under `CODEX_HOME` are unaffected.

### Calling the daemon from your own app

Anything that speaks the Anthropic Messages API can use the pool: point its base URL at
`http://127.0.0.1:4317` and give it the local token from **Settings → Network** as the API
key. No SDK change, no wrapper.

One thing to add, though. Claude Code labels every request with the session and agent it
came from, and that label is what keeps a conversation on one account. Your app sends no
such label, so by default each request is routed on its own — and a batch of requests can
land on several accounts, each one paying a fresh cache miss. Send a stable id instead:

```http
x-tokenwell-session: cv-screening-worker-1
```

Every request carrying that id is treated as one session: it stays on the account it
started on for as long as that account can serve it, keeping its prompt cache warm, and
rotates only when the account hits its threshold, runs out, or becomes unavailable — the
same rules as a Claude Code session. Give each worker, conversation or job its own id and
they spread across your pool instead of piling onto one account.

**Take over** — from the dashboard or the HUD — still wins over all of it, and holds every
request on the account you picked until you release it.

**Knowing when the pool is free.** To hold a batch job back until nobody is working, read
`GET /api/status`:

```json
{ "idle_seconds": 412.5, "serving_now": [] }
```

`idle_seconds` is how long since any account last served a request — `null` when the daemon
has served none since it started, and `0` while a request is open. `serving_now` lists the
accounts serving one at this instant. Don't use `in_use_now` from `/api/profiles` for this:
it deliberately stays true for 15 minutes after the last request so the dashboard's
"Used now" light doesn't flicker between polls, which reads as a false busy.

---

## The dashboard

**http://127.0.0.1:4317/** — everything is managed here.

<div align="center">
<img src="docs/screenshots/profiles.png" alt="Profiles — search, filter, edit thresholds inline">
<br><em>Profiles — edit thresholds inline, enable or disable in one click</em>
</div>

<br>

- **Overview** — account cards (roomy list or compact cells), live usage and cost, model
  breakdown, per-project attribution, and recent activity. The cards widen to fill the
  window, a fixed right-hand column keeps usage, model split, busiest hours and the activity
  log together, and on a narrow window everything stacks into one column.
- **Profiles** — the full table: search, filter, sort, and a
  menu to edit, test, disable, or remove.
- **Stats** — cost and tokens over time, by model, project and account, over ranges
  from today to all time. Also shows which model each request asked for against the one
  that actually served it, an activity grid of calls per day, and what ECO has saved.
- **Activity** — every rotation, session, and config change, filterable and exportable.
- **Settings** — updates, [models parity](#which-gpt-model-runs-your-claude-model),
  auto-start, process controls, the launch command for each CLI, the listen port,
  notifications, export/import, language.
- **Help** — every CLI command, explained.

Numbers update live, without refreshing. Usage meters shift amber then red as an account
nears its threshold, so you see it coming.

The dashboard has a terminal-style look in dark and light themes: JetBrains Mono throughout
(bundled, so it works offline), text meters such as `[######....] 64%`, the logo's teal and
amber, and thin borders with softly rounded corners. It follows your system's reduce-motion
setting, so the animated logo and button movement stay still if you have animations turned off.

Every view has its own URL — `/profiles`, `/stats`, `/activity`, `/settings`, `/help` — so you can
bookmark one, reload without losing your place, and use the browser's back button.

<details>
<summary>More screenshots — stats, activity log, settings, help, light theme</summary>
<br>
<img src="docs/screenshots/statistics.png" alt="Stats — spend over time, by model, project and account">
<br><br>
<img src="docs/screenshots/activity.png" alt="Activity log">
<br><br>
<img src="docs/screenshots/settings.png" alt="Settings">
<br><br>
<img src="docs/screenshots/help.png" alt="Help — every CLI command">
<br><br>
<img src="docs/screenshots/overview-light.png" alt="Light theme">
</details>

---

## ECO — Efficient Context Optimization

Claude Code re-sends the whole conversation every turn, so a long tool output is paid for
again on every subsequent turn. ECO rewrites **what a tool printed** into a shorter form
before the request leaves the daemon, so the same work costs fewer input tokens.

**Off by default.** It changes what the model sees, so it has to be chosen, never inherited.
Turn it on in **Settings → ECO**.

| Mode | What it does |
|---|---|
| **Off** | Nothing is rewritten. The default. |
| **Light** | Collapses repetition and groups long lists. Every error is kept and every cut leaves a count behind. |
| **Aggressive** | Everything in Light, plus it discards detail the model cannot reconstruct. |

Every rewrite, by mode:

| Output | Mode | What ECO does |
|---|---|---|
| Repeated lines | Light | 40 identical lines become one line plus `… (39 duplicate lines, ECO)`. Logs over 2,000 lines are capped and the rest counted. JSON and source code are skipped — there, repeated lines are values. |
| Build and test logs | Light | Every error line kept in place; the first 5 warnings and 3 deprecation notices kept; `Compiling …` lines become `Compiled 84 packages`. |
| `git status` | Light | A count per group (staged, modified, untracked) with the first 10 paths of each. |
| Search results | Light | `path:line` matches grouped by file, first 10 per file, then `… +27 more`. |
| Very long output | Aggressive | 250+ lines: the first 120 and last 60 kept, `… +N lines truncated (ECO)` in between. |
| `git diff` | Aggressive | One summary line per file with its added/removed counts (`+42 -7`); each hunk keeps its first 100 lines and the rest is counted. |
| `git log` | Aggressive | Commit headers and messages kept; embedded diffs dropped. |
| `tree`, `ls`, `find` | Aggressive | `tree` capped at 200 lines; `ls -l` loses its permission/owner/size/date columns, with `node_modules`, `.git` and similar counted rather than listed; `find` grouped by folder, 10 names each. |

What ECO **never** touches: your messages, the model's replies, the system prompt, tool
*inputs*, any tool result marked as an error — an error trace is exactly what the model
needs in full — and any output under 500 characters. It runs before an account is chosen,
so it behaves the same for Claude, Codex and API profiles.

What it guarantees:

- **Deterministic** — the same output is rewritten the same way on every turn, so the prompt
  cache keeps hitting.
- **Never worse** — a rewrite that does not make the output shorter is discarded and the
  original is sent. Never empty.
- **Counted** — every cut says how much went (`… +27 more`, `(39 duplicate lines, ECO)`), and
  running ECO again over text it already shortened changes nothing.
- **Fails open** — if anything inside ECO fails, the original request is sent.

How savings are counted: the **bytes** removed are exact, recorded per request. **Tokens** are
estimated from what that same request was actually billed, and **cost** from that model's
input price, so Statistics marks both as approximate. Settings → ECO shows this same list.

### Primitive speech

ECO shrinks what goes **in**; primitive speech shrinks what comes **out**. Turn it on in
**Settings → ECO → Primitive speech** and the model answers you in fewer words, keeping every
technical fact. It works by adding one short instruction to each agent turn, plus a one-line reminder
on each message you type — the reminder is what makes the style hold against the agent's own
formatting habits. Nothing already written is reworded, and no reply is edited.

| Level | Style |
|---|---|
| **Off** | Normal replies. The default. |
| **Lite** | Full sentences, no filler, hedging or pleasantries. |
| **Full** | Fragments, no articles, no headings or bold: *"Bug in auth middleware. Expiry check uses < not <=. Fix:"* |
| **Ultra** | As short as stays unambiguous — usually a few plain lines. |

- **Always kept exactly:** code, commands, file paths, error messages, numbers, and words that
  flip meaning (*not*, *only*, *unless*). Security warnings and destructive or irreversible
  steps are written in full sentences. Replies stay in your language.
- **Written normally at every level:** files, code comments, commits, documentation, and pull
  request or issue text.
- **No narration** of the model's own reasoning ("Privately…", "Let me…").
- **Everywhere at once:** every session, subagent and account type, Codex included — nothing to
  install per agent. Helper calls (titles, summaries, token counting) are left alone.
- **Cache-safe:** the instruction is the last system block, after Claude Code's own, and each
  message gets the same reminder on every turn, so prompt caching keeps working; changing the
  level mid-session costs one uncached turn.
- **Measured:** each reply records the level it was written under, and **Statistics** shows
  output tokens per reply with and without it (a rough comparison — different requests).

Adapted from the [Caveman](https://github.com/juliusbrussee/caveman) skill by Julius Brussee
(MIT License). Not affiliated with it; "Caveman" is its author's trademark.

---

## HUD - Heads-Up Display (macOS)

A small floating dock that shows every account as a circle with its usage rings, so you can
see the state of your pool without opening the dashboard.

**On macOS you get it automatically.** Installing or updating Tokenwell installs
`HUD - Heads-Up Display.app` into `~/Applications`, registers it to start when you log in,
and opens it — nothing to build, nothing to run. It also appears in the menu bar, showing
the first account in its 15-minute recent-use grace (or the rotation pointer when none is
recent) and how close it is to rotating; this is not the instant `serving_now` signal or
the five-minute **Agents: N** count.

<p align="center">
<img src="docs/screenshots/hud-floating-vertical.png" height="300" alt="HUD floating, vertical">
<img src="docs/screenshots/hud-card-dark.png" height="300" alt="HUD detail card">
<img src="docs/screenshots/hud-docked-right.png" height="300" alt="HUD docked to the right edge">
</p>
<p align="center">
<img src="docs/screenshots/hud-docked-top.png" width="360" alt="HUD docked to the top edge">
<img src="docs/screenshots/hud-floating-horizontal.png" width="360" alt="HUD floating, horizontal">
</p>
<p align="center">
<img src="docs/screenshots/hud-card-light.png" height="300" alt="HUD light theme with a Codex account's card">
</p>

```bash
tw hud status     # is it installed, does it start at login, which version
tw hud install    # fetch and install it again, e.g. after deleting it
tw hud remove     # take it away (app and login item) and keep it away until `tw hud install`
```

The download is verified against a checksum shipped in the source tree before anything is
unpacked, so a bad or tampered file installs nothing and leaves the copy you have alone. If
the download fails — you updated while offline, say — the daemon tries again in the
background, a little less often each time, until it succeeds. It runs on macOS 13 or later,
on both Apple Silicon and Intel Macs.

Building it yourself from a checkout still works and is what you want while changing it:

```bash
cd macos-widget && ./build.sh
```

That builds and installs the bundle to `~/Applications` and launches it (and removes
the old `CapacityWidget.app`, the name it had before, keeping your saved position and settings).

- Drag it anywhere; **Always on top** keeps it above other windows. Drag it near a screen edge and it
  is **pulled onto the edge** and holds there as you keep dragging — slide it along the edge freely;
  pull it about 40 points away to let go. Release it while it is stuck and it **docks**: flush against the edge, its ends curving
  out into it like the display notch, vertical on the left or right, horizontal along the top or bottom, remembered across restarts and display
  changes. **Undock** in the cog menu floats it again.
- An account used recently lights up from inside, in its provider's colour; this 15-minute
  recent-use grace is separate from the five-minute agent count, and several accounts can be lit
  at once. Each account has **two rings**: the outer one is the 5-hour window — green, then amber,
  then red as it nears the switch threshold, the same bands as the Dashboard's bars — and the
  thinner inner one is the weekly window, teal until 90% and red from there. Both windows use
  square-tick rings; while an account serves a request, an amber square orbits the outer ring.
  An account whose provider reports only one window gets a single ring.
- The number under each account names its window with a small subscript (`5h` or `w`). An
  account that needs re-authentication shows **Reauth** in red instead.
- The logo in the middle takes the colour you gave the account on the Profiles page.
- An **API-key** account has no plan windows, so its tile shows the **estimated total cost** so
  far instead (at list rates). If you set a token cap, the ring shows how much of it is used.
- A first launch starts it **always on top**, **Large**, and **Dark**. Anything you change in
  the cog menu is kept.
- It refreshes every 5 seconds (every 2 while the pointer is over it).
- Hover a profile for its detail card: plan, usage windows, reset times, today's spend, and a
  session line — the number of agents and sessions routed through branch pinning (Claude
  Code agents, or apps sending a session id) active in the last 5 minutes; if that is zero but the
  account is in its 15-minute recent-use grace, it says **used recently**; otherwise it shows
  when the account was last used. A separate **oldest pin age**, when a retained pin is
  still inside its one-hour inactivity window, gives the age of the oldest retained branch pin;
  an open response past that pin's retention cutoff can still count as active without an
  **oldest pin age**, and remains counted while silent until the client disconnects or the body
  is closed/finalized, or the transport raises.
  Under that, the model and project of its latest request (a Codex account
  shows the Claude model it translated, e.g. `opus-5 → gpt-6.1-terra`).
- Right-click (or Control-click) a profile to **Take over**, to **Enable** or **Disable** it, or
  to choose whether its percentage shows the **5-hour** or the **weekly** window (**Percentage
  shows**). The choice is remembered per profile; a window the provider does not report is greyed
  out, and the detail card marks the meter the percentage is showing.
- The cog appears on hover: size, orientation and theme (**Dark** or **Light**). On a light
  dock the usage colours, the
  provider marks and the percentages darken so they still read against white.
- Closed it? Reopen from the dashboard — the button directly above the language selector.

It is **read-only apart from "Take over" and Enable/Disable** — the same
`POST /api/profiles/<id>/take-over` and `PATCH /api/profiles/<id>` the Dashboard sends,
authorised with the per-run CSRF token the daemon serves on `/api/status`. It talks only to
`127.0.0.1:4317`, and is currently **macOS only and English only**.

---

## Notifications

Desktop notifications tell you what's happening without watching the dashboard:

| Notification | Tells you |
|---|---|
| **Approaching threshold** | An account is close to switching — before it does |
| **Rotated** | Which account just took over |
| **Quota reset** | An account is available again |
| **Needs attention** | Something needs you: re-auth, or no eligible account left |
| **Update available** | A new version has been released, downloaded, or installed |

Turn them on per category in **Settings → Notifications**, and use **Send test
notification** there to confirm they reach you.

> **Not seeing any?** Check two things. First, **Settings → Notifications** — each
> category has its own switch, and *Rotated* and *Quota reset* are **off by default**, so
> the two most frequent events are silent until you enable them. Second, your OS: on macOS
> your terminal needs permission under **System Settings → Notifications**, or they're
> delivered silently and you never see them.

---

## Updates

> The updater points at this repository (Mabuti/tokenwell). Releases are cut here — see
> [`docs/RELEASING.md`](docs/RELEASING.md). The default mode, *Auto-download only*,
> stages a verified copy but never installs without a click — **Fully manual** is a
> preference, not a safety fix. If you installed from a checkout (`./install.sh` after
> cloning), you can keep updating that way — `git pull` then `./install.sh` — or let the
> in-app updater take over instead; an in-app install replaces
> `~/.local/share/tokenwell/app`, so pick one path, not both.

Tokenwell checks for new releases on its own and does exactly what you
tell it to in **Settings → Updates**:

| Mode | What happens when a release is found |
|---|---|
| **Fully manual** | You're told. Nothing is downloaded. |
| **Auto-download only** | Downloaded and verified, then waits for you to click install. |
| **Auto-download + install** | Downloaded, verified, and installed. Restart to finish. |

How a download is trusted, since this installs code on your machine:

1. The release source is **hardcoded** — nothing in your config can point the
   updater at a different repository.
2. Every request is HTTPS with certificate verification; a non-HTTPS redirect
   is refused.
3. The GitHub API names the commit a release's tag points at. The updater
   clones that tag and **refuses to install unless the commit it actually got
   is that same commit**. Git objects are content-addressed, so altered
   contents cannot produce the expected hash.
4. Your previous installation is kept. If the new version can't even be
   imported, it's **rolled back automatically** — a bad release leaves you on
   the version that worked.

This proves the code came from this repository's history as GitHub reports it.
It is not a signature check: it can't prove GitHub itself, or an account with
push access, is honest. That's a deliberate, documented limit.

## Command reference

Every command is daemon lifecycle or account authentication. **Everything else — accounts,
thresholds, rotation pools, budget caps, export/import, launch commands, the listen port — lives
in the dashboard.** The same list
is in the dashboard under **Help**.

Every command below also works under the short alias **`tw`** — e.g. `tw code`, `tw status`.

<details open>
<summary><b>Getting started</b></summary>

<br>

| Command | What it's for |
|---|---|
| `tokenwell doctor` | Checks your install, credential storage, and config. Run it first, and whenever something seems off. |
| `tokenwell add-account` | Adds a Claude subscription via browser login. Isolated — never disturbs your existing `claude` login. |
| `tokenwell add-codex-account` | Same, for a ChatGPT/Codex subscription. |
| `tokenwell reauth [--profile <id>]` | The **Reauth** button and command appear on **Overview** cards of Claude OAuth (subscription) Profiles that need re-auth. Without `--profile`, it offers a picker; with it, use the Profile's **id**, not its display name. Clicking **Reauth** opens a terminal: on WSL and Linux desktops it runs this install's reauth in a login shell, so `claude` is on `PATH`; on Windows and macOS it opens a new terminal running this install's interpreter. The command on the card is the one to paste into your own terminal on every platform. |

</details>

<details open>
<summary><b>Everyday use</b></summary>

<br>

| Command | What it's for |
|---|---|
| `tokenwell code [--profile <name> | --accounts <name1,name2>]` | **The one you'll use.** Launches `claude` through the Claude Code rotation pool. A pin or list is checked for existence, enabled state, and kind; live usability and cooldown are handled after launch by the gateway. The picker is skipped when the Claude pool strategy is Rotate. Without a pin or `--accounts`, a live check that finds no usable pool account exits 1 before launch; if the one-second live-status read fails, launch proceeds and the gateway applies pool rules. |
| `tokenwell code --profile <name>` | Pin the session to one account instead of rotating; pool usability checks are skipped for pinned launches. |
| `tokenwell code --distribute` | Enables Rotate for this Claude Code session: each new branch, including subagents, takes the next available account in saved pool order, wrapping after the last assignment. Existing branches keep their account while it can serve. |
| `tokenwell codex [--port <n>] [--account <name> | --accounts <name1,name2>] [--] [codex args…]` | Launches the real **Codex CLI**, routed through your pool's enabled Codex/ChatGPT accounts — needs at least one (add-codex-account). Routes with `-c` overrides on the command line only; it never edits `~/.codex/config.toml`. A Codex session never moves the Claude Code rotation, and each Codex session stays on the account that served it until that account runs out, needs re-authentication or is cooling down. With more than one enabled Codex account in the Codex CLI pool, prompts you to pick one; the menu lists pool members first, then enabled Codex accounts outside the pool. Outside-pool accounts appear in the menu but do not count toward showing it. `--account <name>` pins one account; `--accounts <name1,name2>` restricts the launch to an ordered comma-separated list. Pins and lists are checked only for account existence, enabled state, and kind; live usability and cooldown are handled after launch by the gateway. Without a pin or `--accounts`, a live check that finds no usable pool account exits 1 before launch and prints enabled accounts and why they cannot serve; if the one-second live-status read fails, launch proceeds and the gateway applies pool rules. `--port`, `--account`, `--accounts` and `-h`/`--help` are read only right after `codex`, before any other argument (use `tw codex -- --help` for Codex's own help): from the first other argument on, everything goes to `codex` verbatim and in order — including Codex's own `-p`/`--profile`, and a `--port` or `--account` meant for Codex (`tw codex exec --port 9` hands `--port 9` to Codex) — and a `--` right after these options is dropped. |
| `tokenwell desktop` | Route the Claude **desktop app** through your pool, then launch it. `--revert` undoes it. |
| `tokenwell status` | Reports whether the service manager says the daemon is running and whether it answers the local `/health` probe, including its version and pid when available. |
| `tokenwell start` | Run the daemon in this terminal (Ctrl-C to stop). `--port` overrides for this run only; otherwise `TOKENWELL_PORT` if set, then the port saved in Settings. |

</details>

<details>
<summary><b>Background service</b></summary>

<br>

Auto-start on login — the same thing **Settings → Daemon** controls.

| Command | What it's for |
|---|---|
| `tokenwell install` | Start automatically on login (`launchd` / `systemd --user` / Task Scheduler), and start now. |
| `tokenwell uninstall` | Stop starting on login. |
| `tokenwell service-start` | Start the background daemon now. |
| `tokenwell service-stop` | Stop it. |
| `tokenwell hud install` / `status` / `remove` | macOS only. The HUD installs and updates itself, so this is rarely needed: `install` brings it back (or re-downloads it), `status` shows whether it is installed and starts at login, `remove` takes it away **and keeps it away** until you run `install`. |
| `tokenwell restart` | Stop and start the daemon, service-managed or not. Needed after an update replaces the code, since a running process keeps serving the version it started with. |

</details>

<details>
<summary><b>Removing it</b></summary>

<br>

| Command | What it's for |
|---|---|
| `tokenwell purge` | Removes everything: stored credentials, config, usage history, the app and its virtualenv, the CLI symlink, the service registration, and on macOS the HUD. If the Claude desktop app was routed through the pool, its own settings are restored first. Asks for confirmation first, unless you pass `--yes`. `~/.claude` is never touched. |

Credentials are deleted from your OS keystore *before* the config goes, since
the config is the only record of which Profiles exist.

</details>

---

## Troubleshooting

<details>
<summary><b>"Tokenwell — all profiles are out of capacity"</b></summary>
<br>

Every enabled account has used up its window. Requests are answered with **503** and that
message, plus a `Retry-After` header saying how many seconds until the first window
reopens — the dashboard shows the same reset time on each account.

It is said **once** per outage: one line in Activity and one notification, no matter how
many requests get rejected in the meantime. When an account comes back, Activity records
*Capacity is back*, and the next outage is announced afresh.

Nothing to fix if you are simply out of quota — add or enable another account to keep
working. A pool whose accounts are all *disabled* or *need re-auth* reports the different
message *No account in the Claude Code rotation pool can serve right now*, because that one is
a configuration problem.
</details>

<details>
<summary><b>An account needs re-authentication</b></summary>
<br>

The **Reauth** button and command appear on **Overview** cards of Claude OAuth (subscription)
Profiles that need re-auth. Tokens are normally refreshed in the background whether or not an
account is currently in rotation. If they don't, clicking **Reauth** opens a terminal: on WSL
and Linux desktops it runs this install's reauth in a login shell, so `claude` is on `PATH`; on
Windows and macOS it opens a new terminal running this install's interpreter. The command on
the card is the one to paste into your own terminal on every platform. You can also run
`tokenwell reauth --profile <id>` to target one OAuth
Profile directly. Without the flag, it lists whichever accounts actually need it, so there's
no guessing.
Once it is signed back in, its usage is read straight away, so the Dashboard and the HUD
show real numbers for it within seconds instead of at the next scheduled read.

The Dashboard card button is for Claude OAuth (subscription) Profiles. It is separate from
the HUD's **Reauth** status word, which only reports that an account needs attention.
</details>

<details>
<summary><b>"Waiting for API response · will retry … check your network"</b></summary>
<br>

Claude Code shows this when a request has had no answer for three minutes, then sends it
again — while the first is still being worked on. Since 1.3.1 the proxy prevents it: when a
streaming request's upstream has not answered after 10 seconds, the proxy starts the response
itself and sends the same keep-alive pings the Anthropic API sends while a model thinks, until
the real answer arrives. If that answer is an error, it reaches Claude Code as the provider's
own error event, handled as it would be on a direct connection.

Still seeing it? The upstream itself is unreachable — check Activity for *could not reach
upstream*.
</details>

<details>
<summary><b><code>tokenwell: command not found</code></b></summary>
<br>

`~/.local/bin` isn't on your `PATH`:

```bash
export PATH="$HOME/.local/bin:$PATH"
```
</details>

<details>
<summary><b>The dashboard won't load</b></summary>
<br>

```bash
tokenwell status
tokenwell doctor
```

On macOS, the credential-store check can report `available` while Keychain is locked. In that case, requests fail with the existing per-profile errors; unlock Keychain and retry.

If it's installed but stopped: `tokenwell service-start`. Logs are in
`~/.tokenwell/logs/`.

Credential-store checks have three outcomes: available, locked, or unreachable. Locked means the login keyring must be unlocked; that request fails without cooling or rotating the account. Unreachable means the daemon cannot reach the store; it latches the outage and retries every 10 seconds. After the store recovers, requests resume within about 10 seconds. Linux and WSL secret lookups wait up to 30 seconds when `DISPLAY` or `WAYLAND_DISPLAY` is set (to allow an unlock prompt), and 5 seconds without a display.
</details>

<details>
<summary><b>Rotation isn't happening</b></summary>
<br>

Check Settings → Routing → Rotation pools: the next account must be in the relevant tool pool, enabled,
and available. The list order determines which account is tried next. The activity log records every rotation and every reason one
was skipped.
</details>

<details>
<summary><b>Port 4317 is taken</b></summary>
<br>

Save the port you want as the setting, then install with no flag so the service reads it.
The dashboard won't "change" to the port it's already on, so start it on a scratch port
for this one step:

```bash
tokenwell start --port 4401        # scratch port; dashboard at http://127.0.0.1:4401/
#   → Settings → Port → 4400 → Apply
#   Ctrl-C
tokenwell install                  # no flag: reads the saved port
```

You'll see either *Saved — applies the next time the daemon starts* (no service registered
yet) or *Moving the dashboard to port 4400* (a service was already registered and has just
been rewritten). Ctrl-C the scratch daemon either way; `install` is then harmless.

Or skip the dashboard: put `{"settings": {"port": 4400}}` in `~/.tokenwell/config.json`
— create the file if it doesn't exist, merge into `settings` if it does — and run
`tokenwell install`.

Every later command resolves to the saved port, unless `TOKENWELL_PORT` is set,
which wins. `--port` on its own is for that one run and isn't remembered. Once the service
is installed, **Settings → Port** does the restart and the unit rewrite for you.
</details>

<details>
<summary><b>After a reboot, requests report a credential-store error (Linux / WSL)</b></summary>
<br>

On Linux and WSL the usual cause is that the login keyring is locked and nothing unlocked
it at sign-in, so the daemon can't read its tokens. The request returns HTTP 503 with a
credential-store error naming the reason; this is not a quota problem. Run
`tokenwell doctor` to see the shell and daemon store status. Follow
[`docs/linux-keyring.md`](docs/linux-keyring.md) to fix the keyring. Stop the daemon before
restarting the keyring, or it can come back locked again; if the daemon was started outside
your user session, run `tokenwell restart` after fixing it.
</details>

<details>
<summary><b><code>tw codex</code> says "Codex CLI (`codex`) not found on PATH"</b></summary>
<br>

The Codex CLI itself isn't installed, or isn't on `PATH` — `tw codex` checks for it before
starting anything, so nothing is launched. Install it from
[github.com/openai/codex](https://github.com/openai/codex) and try again.
</details>

<details>
<summary><b><code>tw codex</code> says "No account in the Codex CLI rotation pool can serve"</b></summary>
<br>

`tw codex` only routes through codex-kind Profiles — an Anthropic/Claude account can never
serve it, enabled or not. Add a Codex/ChatGPT account with `tokenwell add-codex-account`,
or add an existing enabled account to Settings → Routing → Rotation pools → Codex CLI. A new account joins the Codex CLI pool only;
it does not serve Claude Code unless you add it to that pool.
</details>

<details>
<summary><b><code>tw codex --account &lt;name&gt;</code> doesn't match anything</b></summary>
<br>

If it matches an *enabled* Claude account, `tw codex` says *"'&lt;account&gt;' is not a Codex
account — `tw codex` only routes through codex-kind Profiles."*, naming the matched account.
Otherwise — no match, or a match that's disabled — it says *"No enabled Codex account matches
--account '&lt;what you typed&gt;'."* and,
when you do have other enabled Codex accounts, lists them. Either way, rerun with the exact
name or id of an enabled Codex account (the dashboard shows both).
</details>

<details>
<summary><b>Every Codex account is out of quota, or briefly rate-limited</b></summary>
<br>

When every account in the Codex CLI pool is used up, the gateway refuses the request with **429**
and `Retry-After` when known. The response names when an account is next available; the Codex CLI
does not retry a 429 on its own. Add or enable another Codex account, or wait for the
reset, then run the command again.

If nothing else can take the request and any account it tried was only briefly rate-limited
(a short, non-quota 429), you get a **503** instead — even when the other accounts are out of
quota — which the Codex CLI retries on its own. When another account can serve, the request
just moves there. An account that is only cooling down gets one more try before that, and its
answer is passed back (a short 429 from it becomes the same 503).
</details>

<details>
<summary><b><code>CERTIFICATE_VERIFY_FAILED</code> — adding an account or checking for updates fails (macOS)</b></summary>
<br>

You see *"Could not reach Anthropic to resolve this account: … CERTIFICATE_VERIFY_FAILED"*
when adding an account, *"Could not reach GitHub: CERTIFICATE_VERIFY_FAILED"* under
**Settings → Updates**, or the same error on every request the proxy makes.

The Python from python.org ships on macOS with no CA certificates until you run its
*Install Certificates.command*, so every HTTPS call fails verification. Current versions
notice the empty store and use the operating system's CA bundle instead, so in the default
setup the release after 1.3.1.2 and everything later need nothing from you. Check with
`tw doctor`: its **TLS certificates** line reads *OK* and says which store it uses, or
*MISSING* if none was found. If it shows *MISSING* and names `SSL_CERT_FILE` or
`SSL_CERT_DIR`, that variable is set and isn't overridden: point it at a valid CA bundle
file (or certificate directory), or unset it.

Versions up to and including 1.3.1.2 can't fix this themselves, and can't update to a
version that does — the update check is one of the calls that fails. Either:

- **Re-run the install command** from [Install](#install). `curl` and `git` use the
  operating system's trust, not Python's, so it installs the current version:

  ```bash
  curl -fsSL https://raw.githubusercontent.com/Mabuti/tokenwell/main/install.sh | bash
  ```

- **Or fix Python's store**: run *Install Certificates.command* from the Python folder in
  `/Applications`, then `tw restart` — a running service keeps the broken trust until it
  restarts — and update as usual.
</details>

---

## Where your data lives

| What | Where |
|---|---|
| Credentials | macOS Keychain / Linux Secret Service / Windows DPAPI — never plaintext on disk |
| Account configuration | `~/.tokenwell/config.json` (on Windows, a legacy install keeps using `~/.claude-unlimited/config.json`) |
| Usage history, activity log, project attribution | `~/.tokenwell/tokenwell.db` — one local SQLite file, kept in full (older `*.jsonl` logs are imported once on first start and renamed `*.imported`); on Windows, the legacy database stays at `~/.claude-unlimited/claude_unlimited.db` |
| Logs | `~/.tokenwell/logs/` (on Windows, legacy install logs remain in `~/.claude-unlimited/logs/`) |
| Your Claude Code setup | `~/.claude` — untouched |

## Security

- Binds to `127.0.0.1` only, and refuses to bind anywhere else.
- `claude` authenticates with a local placeholder token, never your real credentials.
- The dashboard API is CSRF-protected with a strict Content-Security-Policy.
- Nothing local is ever transmitted anywhere except the provider you configured.

Full threat model and vulnerability reporting: [`SECURITY.md`](SECURITY.md).

## Requirements

- **macOS, Linux, or Windows** — macOS is verified on real hardware; development runs day-to-day
  under **WSL (Ubuntu)**. Other Linux desktops and Windows are a real but less-exercised path
  ([details](docs/adr/0005-windows-linux-backends-unverified-first-cut.md)).
- **Python 3.10+** (with `venv`), **git**, and the **`claude`** CLI — plus **`codex`** if
  you'll pool Codex accounts.
- The HUD needs **macOS 13** or later; everything else runs without it.
- On Linux: **`libsecret-tools`** and a running Secret Service provider. Under WSL that means
  **`gnome-keyring`** plus the unlock unit from [`docs/linux-keyring.md`](docs/linux-keyring.md).

## A note on Terms of Service

Tokenwell automates something you could do by hand: switching to another of your
own accounts when one runs low. It uses only credentials you configure, runs entirely on
your machine, and is fully open source.

Anthropic hasn't explicitly endorsed automated multi-account rotation. This project
deliberately avoids what would make that worse — no quota probing, no keep-warm traffic,
nothing that acts without a real request from you. Use your own judgment about your own
accounts' terms.

## Development

```bash
python3 -m pip install -e ".[dev]"
python3 -m pytest tests/
```

`pytest` is the only extra the `dev` install adds — the daemon itself still
needs nothing but the standard library and `cryptography`.

The HUD's pure logic (edge snapping) has its own tests: `cd macos-widget && swift test`.

No frontend build step — `tokenwell/static/` is plain HTML/CSS/JS.
See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the module map, and
[`CONTRIBUTING.md`](CONTRIBUTING.md) for the ground rules.

Adding a language is one file: copy `tokenwell/locales/en.json` and translate it.

## Roadmap

- **Release notes after every update** — on the first launch after an update, a short notice lists
  the models added and retired for each service, and every setting on that machine that was moved to
  a new model because its old model is no longer available (where it was set, old model, new model).
  A setting is changed only when its model is gone.
- **More services** — Grok and Gemini accounts alongside Claude and ChatGPT/Codex, using the same
  pools, model list and release notes.
- **Signed releases** — the updater verifies that a downloaded release matches the commit
  GitHub names for its tag, which proves the code came from this repository's history. A
  detached signature would additionally prove authorship; not implemented yet.
- **Real-hardware verification on Linux and Windows** — the code exists and is unit-tested,
  but needs someone running it for real. [`CONTRIBUTING.md`](CONTRIBUTING.md#os-support-status)
  has what to check.

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md). Keep the backend dependency-free, keep OS-specific
code behind the existing interfaces, and keep account management in the dashboard.

Bug reports and PRs welcome — especially from Linux and Windows users.

## License

[MIT](LICENSE) — do whatever you'd like with it.

<sub>Statistics charts use <a href="https://github.com/leeoniya/uPlot">uPlot</a> © Leon Sorokin,
MIT (<a href="tokenwell/static/vendor/LICENSE">license</a>).</sub>

<div align="center">
<br>
If this saves you a session, <a href="https://ko-fi.com/devdock">buy me a coffee</a> ☕
</div>

Dashboard typography uses JetBrains Mono v2.304, distributed under the SIL Open Font License; the HUD bundles the same font. See `tokenwell/static/vendor/OFL.txt`.
