"""Keep legacy launcher aliases out of user-facing command hints."""
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parent.parent
LEGACY_COMMAND = re.compile(
    r"\b(?:cu|claude-unlimited)\s+"
    r"(?:code|codex|doctor|status|start|stop|restart|install|uninstall|purge|"
    r"hud|desktop|add-account|add-codex-account|reauth|service-start|service-stop)\b",
    re.IGNORECASE,
)


def test_user_facing_copy_does_not_advertise_legacy_commands():
    files = list((ROOT / "tokenwell/locales").glob("*.json"))
    files += [p for p in (ROOT / "tokenwell/static").glob("*") if p.suffix in {".html", ".js", ".css"}]
    files += [
        ROOT / "tokenwell/cli.py",
        ROOT / "tokenwell/gateway.py",
        ROOT / "macos-widget/Sources/HUD/HUDApp.swift",
    ]
    hits = [
        f"{path.relative_to(ROOT)}: {match.group(0)}"
        for path in files if path.is_file()
        for match in LEGACY_COMMAND.finditer(path.read_text(encoding="utf-8"))
    ]
    assert not hits, "Legacy launcher command shown to users:\n" + "\n".join(hits)
