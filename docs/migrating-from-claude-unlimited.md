# Migrating from Claude Unlimited to Tokenwell

Claude Unlimited is no longer supported or maintained. It continues as **Tokenwell**, in this
repository. This page moves an existing Claude Unlimited install to Tokenwell.

**You should not need to sign in to your accounts again.** On Windows, read the note in step 2
before you rely on that. When you install with the Tokenwell installer, Tokenwell takes over your existing accounts (Claude subscriptions, ChatGPT/Codex
subscriptions and API keys), settings, rotation setup and usage history. How it does that
depends on your platform:

| | macOS, Linux, WSL | Windows |
|---|---|---|
| Data directory | Moved from `~/.claude-unlimited` to `~/.tokenwell` on Tokenwell's first start. A link is left at `~/.claude-unlimited`. | Stays in `~/.claude-unlimited`. Nothing is moved. |
| Stored credentials | Kept in the macOS Keychain or the Linux Secret Service. Tokenwell reads each one under its old Claude Unlimited name. The first time it uses one, it copies it to the new name, reads the copy back to confirm it, and only then removes the old entry. If the copy fails, Tokenwell keeps using the old entry. | Kept as encrypted files inside the data directory. They stay where they are and Tokenwell reads them as they are. This path is not yet confirmed on real Windows machines; see the Windows note in step 2. |

Updating Claude Unlimited in place does not switch you to Tokenwell. Use the Tokenwell installer
below.

## Before you start

- Close any `cu code` or `claude-unlimited code` sessions you have open. The installer stops the
  Claude Unlimited background service, and those sessions lose their connection when it does.
- **If you have tried Tokenwell before** and `~/.tokenwell` already holds a `config.json` or a
  database, Tokenwell uses that directory and ignores `~/.claude-unlimited`. The two are not
  merged. To migrate your Claude Unlimited data, rename the old `~/.tokenwell` out of the way
  first (for example to `~/.tokenwell.old`).
- **WSL users:** your login keyring must be unlocked, exactly as it had to be for Claude
  Unlimited. If it is locked, Tokenwell cannot read your credentials and the accounts look
  signed out. See [Linux keyring setup](linux-keyring.md).

## 1. Run the Tokenwell installer

**macOS, Linux and WSL:**

```bash
curl -fsSL https://raw.githubusercontent.com/Mabuti/tokenwell/main/install.sh | bash
```

**Windows (PowerShell):**

```powershell
irm https://raw.githubusercontent.com/Mabuti/tokenwell/main/install.ps1 | iex
```

The installer keeps your Claude Unlimited port: a custom port you saved in its settings, or
otherwise the port its background service was running on. A valid `TOKENWELL_PORT` or
`CLAUDE_UNLIMITED_PORT` environment variable, if set, still takes priority.

**WSL:** the background service needs systemd. If Claude Unlimited ran as a service on WSL,
systemd is already on. If not, see [Installing under WSL](../README.md#installing-under-wsl)
first.

**Installed from a source checkout** (`pip install -e .`)? On macOS, Linux and WSL, clone
Tokenwell and run `./install.sh` from the new checkout. On Windows, use the PowerShell command
above; it installs Tokenwell from GitHub, not from a local checkout. Do not use `pip install -e .`
on its own for the migration: it skips the steps below, including the backup.

The installer:

1. stops the Claude Unlimited background service (`claude-unlimited.service` on Linux,
   `com.claude-unlimited.daemon` on macOS, the `ClaudeUnlimitedDaemon` scheduled task on
   Windows);
2. copies `~/.claude-unlimited` to a timestamped backup, `~/.claude-unlimited.bak-<date>-<time>`;
3. installs Tokenwell, registers its own background service and starts it. On macOS, Linux and
   WSL, that first start moves your data to `~/.tokenwell`.

If the install fails before your data has moved, the installer tries to start Claude Unlimited
again. If your data has already moved, it leaves Claude Unlimited stopped and tells you to run
`tokenwell start`. If it cannot restart Claude Unlimited, it says so. Either way, read the last
lines the installer prints.

At the end the installer prints "Next steps" that suggest `tokenwell add-account`. **Skip
those.** They are for new installs. Your accounts are already there.

## 2. Check that everything came across

```bash
tokenwell status    # the daemon is running and answers
tokenwell doctor    # install, credential storage and config are healthy
```

Then open the dashboard (the installer prints its address). The **Overview** page should list
the same accounts you had in Claude Unlimited, with their usage.

If the `tokenwell` command is not found: on macOS, Linux and WSL, add `~/.local/bin` to your
`PATH` as the installer's last lines say; on Windows, open a new PowerShell window.

**Windows note:** Tokenwell's Windows credential storage has not yet been confirmed on real
Windows machines. On Windows, check every account on the Overview page before you rely on it,
and keep the installer's backup until you have.

## 3. Carry on working

```bash
tokenwell code     # Claude Code
tokenwell codex    # the Codex CLI, through your ChatGPT/Codex accounts
```

The old command names still work: `cu code`, `cu status` and `claude-unlimited` all run Tokenwell
now. Your Claude Code projects and `~/.claude` are not touched. On macOS, the installer also
installs the HUD.

## If an account asks you to sign in

This should not happen as part of the migration. Three different things can look like it.

**The provider rejected a login.** Most often the login had already expired or been revoked;
Claude Unlimited would have asked for it too.

- **Claude subscription:** the Overview card shows a **Reauth** button. Run
  `tokenwell reauth --profile <id>` for that one account; the command on the card is the exact
  one to paste.
- **ChatGPT/Codex account:** the card says "needs re-authentication" and has no button. Run
  `tokenwell add-codex-account` and sign in with the same ChatGPT account; Tokenwell refreshes the
  existing account in place instead of adding a new one.

**Every request fails until you unlock (Linux, WSL).** The login keyring is locked, most often on
WSL after a restart. Tokenwell cannot read any stored login, so requests fail rather than moving
to another account. Unlock the keyring (see [Linux keyring setup](linux-keyring.md)) and try
again; run `tokenwell restart` only if requests still fail. Nothing needs signing in again.

**Some accounts stop serving, with no sign-in prompt.** Tokenwell could not read one account's
stored login while the keystore itself looked available. Its card shows "cooldown": Tokenwell
rests that account for a short time (at most 30 minutes) and moves on to the next one. With only
one account, or a session pinned to that account, requests fail until the rest period ends.

- **macOS:** the usual cause is a locked login keychain. Unlock it (for example in Keychain
  Access); the accounts return once their rest period ends.
- **Windows:** `tokenwell doctor` does not check that each credential file can be decrypted, so
  it may report everything as healthy. If accounts that worked just before the migration stop
  serving like this, keep the installer's backup and report it as an issue on this repository.

Do not remove and re-add accounts to fix any of these. Signing in again as above keeps the
existing profile and its settings; removing and re-adding does not.

## Going back

Migration is meant to be one-way. Once Tokenwell has started on your data, keep the timestamped
backup the installer made if you might want to return.

To return to Claude Unlimited:

1. Stop Tokenwell and remove its service: `tokenwell service-stop`, then `tokenwell uninstall`.
2. **macOS, Linux, WSL:** remove the link and put the backup back:

   ```bash
   rm ~/.claude-unlimited          # the link only; this does not delete ~/.tokenwell
   mv ~/.claude-unlimited.bak-<date>-<time> ~/.claude-unlimited
   mv ~/.tokenwell ~/.tokenwell.old
   ```

   Moving `~/.tokenwell` aside matters: if you install Tokenwell again later, a populated
   `~/.tokenwell` is used instead of your Claude Unlimited data.

   **Windows:** rename the current `~/.claude-unlimited` out of the way (for example to
   `~/.claude-unlimited.tokenwell`), then rename the backup to `~/.claude-unlimited`.
3. Reinstall Claude Unlimited from
   [github.com/Mabuti/claude-unlimited](https://github.com/Mabuti/claude-unlimited), using its
   latest release. Do not use a Tokenwell release (`v2.0.0` and later).

On macOS, Linux and WSL, credentials Tokenwell has already moved to its new keystore names are
not in the backup, so those accounts would need to sign in again under Claude Unlimited. On
Windows the credential files are inside the backup, so no sign-in is needed.

## More detail

The main README's [Upgrading from Claude Unlimited](../README.md#upgrading-from-claude-unlimited)
section covers the installer and directory rules in more depth.
