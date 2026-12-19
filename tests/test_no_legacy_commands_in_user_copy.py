"""Keep legacy launcher aliases out of user-facing command hints."""
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parent.parent
LEGACY_COMMAND = re.compile(
    r"(?:`(?:cu|claude-unlimited)`|\bcu['’]s\b|"
    r"\b(?:short\s+)?alias\s+(?:`?cu`?|`?claude-unlimited`?)\b|"
    r"\b(?:run|use|launch|command)\s+(?:`?cu`?|`?claude-unlimited`?)\b|"
    r"\b(?:cu|claude-unlimited)\s+"
    r"(?:code|codex|doctor|status|start|stop|restart|install|uninstall|purge|"
    r"hud|desktop|add-account|add-codex-account|reauth|service-start|service-stop)\b|"
    r"\bClaude Unlimited\b)",
    re.IGNORECASE,
)


def test_user_facing_copy_does_not_advertise_legacy_commands():
    files = list((ROOT / "tokenwell/locales").glob("*.json"))
    files += [p for p in (ROOT / "tokenwell/static").glob("*") if p.suffix in {".html", ".js", ".css"}]
    files += [ROOT / "README.md"]
    files += [
        ROOT / "tokenwell/gateway.py",
        ROOT / "macos-widget/Sources/HUD/HUDApp.swift",
    ]
    hits = [
        f"{path.relative_to(ROOT)}: {match.group(0)}"
        for path in files if path.is_file()
        for match in LEGACY_COMMAND.finditer(path.read_text(encoding="utf-8"))
    ]
    for args in (["--help"], ["codex", "--help"]):
        result = subprocess.run(
            [sys.executable, "-m", "tokenwell", *args],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        hits.extend(f"CLI help: {match.group(0)}" for match in LEGACY_COMMAND.finditer(result.stdout))
    assert not hits, "Legacy launcher command shown to users:\n" + "\n".join(hits)


def test_guard_rejects_alias_prose_and_command_tokens():
    for text in (
        "the short alias is `cu`",
        "cu's options are shown here",
        "use alias cu",
        "run cu",
        "cu doctor",
    ):
        assert LEGACY_COMMAND.search(text), text
    assert not LEGACY_COMMAND.search("Lucrează cu contul tău")
