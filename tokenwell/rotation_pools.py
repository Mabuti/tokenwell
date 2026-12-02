"""Registry for launch tools and the account kinds assigned to their pools."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ToolSpec:
    kind: str
    label_key: str
    default_command: str
    used_by: str
    allowed_profile_kinds: tuple[str, ...]
    home_profile_kinds: tuple[str, ...]


# Adding a launcher or changing pool eligibility/home placement happens here.
TOOLS = (
    ToolSpec("claude", "settings.launchers.claude", "claude", "tokenwell code",
             ("oauth", "api", "codex"), ("oauth", "api")),
    ToolSpec("codex", "settings.launchers.codex", "codex", "tokenwell add-codex-account",
             ("codex",), ("codex",)),
)

TOOL_KINDS = tuple(tool.kind for tool in TOOLS)
ALLOWED_PROFILE_KINDS = {tool.kind: tool.allowed_profile_kinds for tool in TOOLS}
HOME_POOL_BY_PROFILE_KIND = {
    profile_kind: tool.kind
    for tool in TOOLS
    for profile_kind in tool.home_profile_kinds
}

STRATEGY_LABEL_KEYS = {"fill_first": "settings.pools.fill_first", "rotate": "settings.pools.rotate"}
