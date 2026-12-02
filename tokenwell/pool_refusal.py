"""Shared wording for empty rotation-pool refusals."""

def pool_refusal_detail(label: str, accounts: list[dict], order: list[str]) -> str:
    """Render the per-account reasons used by both launchers and gateway."""
    lines = [f"No account in the {label} rotation pool can serve right now:"]
    for account in accounts:
        profile_id = account["id"]
        if profile_id not in order:
            reason = "not in the pool"
        else:
            state = account.get("state")
            reset_at = account.get("reset_at")
            if state == "auth_invalid":
                reason = "needs re-authentication"
            elif state == "cooldown":
                reason = f"cooling down until {reset_at.astimezone():%H:%M}" if reset_at else "cooling down"
            elif state in ("exhausted", "draining"):
                reason = f"used up until {reset_at.astimezone():%H:%M}" if reset_at else "used up"
            elif state == "disabled":
                reason = "disabled"
            elif state is None:
                reason = "not available (unknown)"
            elif state in ("eligible", "available"):
                reason = "available"
            else:
                reason = f"not available ({state})"
        lines.append(f"{account['name']} — {reason}")
    lines.append("Add accounts in Settings → Routing → Rotation pools.")
    return "\n".join(lines)


def has_available_pool_account(accounts: list[dict], order: list[str]) -> bool:
    return any(account["id"] in order and account.get("state") in ("eligible", "draining", "available")
               for account in accounts)
