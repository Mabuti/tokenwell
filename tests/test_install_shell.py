import os
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parent.parent


def _run_setup_venv(tmp_path, fail_pip=False, interrupted=False, broken_current=False):
    home = tmp_path / "home"
    install_root = home / ".local/share/tokenwell"
    old_venv = install_root / "venv"
    if not interrupted or broken_current:
        (old_venv / "bin").mkdir(parents=True)
        if broken_current:
            (old_venv / "bin/python").write_text(
                "#!/bin/sh\nexit 1\n", encoding="utf-8")
            (old_venv / "bin/python").chmod(0o755)
        else:
            (old_venv / "bin/python").write_text(
                "#!/bin/sh\n[ \"$1\" = -I ] && exit 0\nexit 1\n", encoding="utf-8")
            (old_venv / "bin/python").chmod(0o755)
        (old_venv / "old-venv-marker").write_text("preserve", encoding="utf-8")
    backup = install_root / "venv.previous"
    if interrupted:
        (backup / "bin").mkdir(parents=True)
        (backup / "bin/python").write_text(
            "#!/bin/sh\n[ \"$1\" = -I ] && exit 0\nexit 1\n", encoding="utf-8")
        (backup / "bin/python").chmod(0o755)
        (backup / "interrupted-run-marker").write_text("keep", encoding="utf-8")

    stub_dir = tmp_path / "bin"
    stub_dir.mkdir()
    for name in ("rm", "mv"):
        (stub_dir / name).symlink_to(shutil.which(name))
    python3 = stub_dir / "python3"
    python3.write_text(
        "#!/bin/bash\n"
        f"'{shutil.which('python3')}' \"$@\" || exit $?\n"
        "venv=\"${@: -1}\"\n"
        "cat > \"$venv/bin/pip\" <<'PIP'\n"
        "#!/bin/sh\n"
        "venv=\"$(dirname \"$0\")/..\"\n"
        "case \"$*\" in *tokenwell/app*) \"$venv/bin/python\" -c \"import site; open(site.getsitepackages()[0] + '/checkout.pth', 'w').write('$TEST_SOURCE_DIR')\" ;; esac\n"
        f"{'exit 1' if fail_pip else 'exit 0'}\n"
        "PIP\n"
        "chmod +x \"$venv/bin/pip\"\n",
        encoding="utf-8",
    )
    python3.chmod(0o755)
    harness = (
        'source "$INSTALL_SCRIPT"\n'
        'INSTALL_ROOT="$TEST_INSTALL_ROOT"\n'
        'VENV_BACKUP="$INSTALL_ROOT/venv.previous"\n'
        'SOURCE_DIR="$TEST_SOURCE_DIR"\n'
        'setup_venv\n'
    )
    env = os.environ.copy()
    env.update({
        "PATH": str(stub_dir) + os.pathsep + env["PATH"],
        "PYTHONPATH": str(ROOT),
        "INSTALL_SCRIPT": str(ROOT / "install.sh"),
        "TEST_INSTALL_ROOT": str(install_root),
        "TEST_SOURCE_DIR": str(ROOT),
    })
    result = subprocess.run(
        ["bash", "-c", harness], cwd=ROOT, env=env,
        capture_output=True, text=True,
    )
    return result, install_root


def test_installer_rebuilds_foreign_venv_and_keeps_backup_until_port_lookup(tmp_path):
    result, install_root = _run_setup_venv(tmp_path)
    assert result.returncode == 0, result.stderr
    rebuilt_python = install_root / "venv/bin/python"
    assert rebuilt_python.exists()
    assert subprocess.run([str(rebuilt_python), "-c", "import sys; print(sys.version_info >= (3, 10))"],
                          capture_output=True, text=True).stdout.strip() == "True"
    assert (install_root / "venv.previous/old-venv-marker").read_text() == "preserve"


def test_installer_restores_previous_venv_when_rebuild_validation_fails(tmp_path):
    result, install_root = _run_setup_venv(tmp_path, fail_pip=True)
    assert result.returncode != 0
    assert (install_root / "venv/old-venv-marker").read_text() == "preserve"
    assert not (install_root / "venv.previous").exists()


@pytest.mark.parametrize("fail_pip", [False, True])
def test_installer_preserves_interrupted_backup_and_restores_it_on_failure(tmp_path, fail_pip):
    result, install_root = _run_setup_venv(tmp_path, interrupted=True, fail_pip=fail_pip)
    assert (result.returncode != 0) is fail_pip, result.stderr
    if fail_pip:
        assert (install_root / "venv/interrupted-run-marker").read_text() == "keep"
        assert not (install_root / "venv.previous").exists()
    else:
        assert (install_root / "venv.previous/interrupted-run-marker").read_text() == "keep"
        assert (install_root / "venv/bin/python").exists()


def test_installer_prefers_usable_previous_to_broken_venv(tmp_path):
    result, install_root = _run_setup_venv(tmp_path, interrupted=True, broken_current=True)
    assert result.returncode == 0, result.stderr
    assert (install_root / "venv.previous/interrupted-run-marker").read_text() == "keep"


def test_venv_check_ignores_a_tokenwell_package_in_installer_cwd(tmp_path):
    install_root = tmp_path / "install"
    python = install_root / "venv/bin/python"
    python.parent.mkdir(parents=True)
    python.write_text(
        f"#!/bin/sh\nexec {shlex.quote(shutil.which('python3'))} -S \"$@\"\n",
        encoding="utf-8",
    )
    python.chmod(0o755)
    fake_package = tmp_path / "tokenwell"
    fake_package.mkdir()
    (fake_package / "__init__.py").write_text("", encoding="utf-8")
    (fake_package / "config.py").write_text("def resolve_install_port(): pass\n", encoding="utf-8")
    harness = (
        'source "$INSTALL_SCRIPT"\n'
        'INSTALL_ROOT="$TEST_INSTALL_ROOT"\n'
        'if venv_usable "$INSTALL_ROOT/venv"; then exit 1; else exit 0; fi\n'
    )
    result = subprocess.run(
        ["bash", "-c", harness], cwd=tmp_path,
        env={**os.environ, "INSTALL_SCRIPT": str(ROOT / "install.sh"),
             "TEST_INSTALL_ROOT": str(install_root), "PYTHONPATH": str(tmp_path)},
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr


def test_installer_finishes_after_doctor_failure_without_restarting_legacy_service(tmp_path):
    install_root = tmp_path / "install"
    (install_root / "venv").mkdir(parents=True)
    (install_root / "venv/new-venv-marker").write_text("new", encoding="utf-8")
    backup = install_root / "venv.previous"
    backup.mkdir()
    (backup / "old-venv-marker").write_text("old", encoding="utf-8")
    cli = tmp_path / "tokenwell"
    cli.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    cli.chmod(0o755)
    systemctl_calls = tmp_path / "systemctl.calls"
    systemctl = tmp_path / "systemctl"
    systemctl.write_text("#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$SYSTEMCTL_CALLS\"\nexit 0\n", encoding="utf-8")
    systemctl.chmod(0o755)
    harness = (
        'source "$INSTALL_SCRIPT"\n'
        'INSTALL_ROOT="$TEST_INSTALL_ROOT"\n'
        'VENV_BACKUP="$INSTALL_ROOT/venv.previous"\n'
        'BIN_DIR="$TEST_BIN_DIR"\n'
        'CLI="$TEST_CLI"\n'
        'trap on_exit EXIT\n'
        'LEGACY_SERVICE_STOPPED=1\n'
        'check_install_doctor\n'
        'test -f "$INSTALL_ROOT/venv.previous/old-venv-marker"\n'
        'LEGACY_SERVICE_STOPPED=0\n'
        'resolve_install_port\n'
        'on_exit\n'
    )
    python = install_root / "venv/bin/python"
    python.parent.mkdir(parents=True)
    python.write_text("#!/bin/sh\nprintf '%s\\n' 4317\n", encoding="utf-8")
    python.chmod(0o755)
    result = subprocess.run(
        ["bash", "-c", harness], cwd=ROOT,
        env={**os.environ, "INSTALL_SCRIPT": str(ROOT / "install.sh"),
             "TEST_INSTALL_ROOT": str(install_root), "TEST_BIN_DIR": str(tmp_path),
             "TEST_CLI": str(cli), "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
             "SYSTEMCTL_CALLS": str(systemctl_calls)},
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert (install_root / "venv/new-venv-marker").read_text() == "new"
    assert not backup.exists()
    assert "Install finished" not in result.stdout
    assert not systemctl_calls.exists() or "start claude-unlimited.service" not in systemctl_calls.read_text()


@pytest.mark.parametrize(("python_body", "expected_status", "backup_remains"), [
    ("#!/bin/sh\nexit 1\n", 1, True),
    ("#!/bin/sh\nprintf '%s\\n' 4317\n", 0, False),
])
def test_installer_discards_venv_backup_only_after_successful_port_lookup(
    tmp_path, python_body, expected_status, backup_remains
):
    install_root = tmp_path / "install"
    python = install_root / "venv/bin/python"
    python.parent.mkdir(parents=True)
    python.write_text(python_body, encoding="utf-8")
    python.chmod(0o755)
    backup = install_root / "venv.previous"
    backup.mkdir(parents=True)
    harness = (
        'source "$INSTALL_SCRIPT"\n'
        'INSTALL_ROOT="$TEST_INSTALL_ROOT"\n'
        'VENV_BACKUP="$INSTALL_ROOT/venv.previous"\n'
        'resolve_install_port\n'
    )
    result = subprocess.run(
        ["bash", "-c", harness], cwd=ROOT,
        env={**os.environ, "INSTALL_SCRIPT": str(ROOT / "install.sh"),
             "TEST_INSTALL_ROOT": str(install_root)},
        capture_output=True, text=True,
    )
    assert result.returncode == expected_status
    assert backup.exists() is backup_remains


def _installer_stub_path(tmp_path):
    stub_dir = tmp_path / "stub-bin"
    stub_dir.mkdir()
    for name in ("dirname", "grep"):
        (stub_dir / name).symlink_to(shutil.which(name), target_is_directory=False)
    stubs = {
        "uname": "printf '%s\\n' Linux\n",
        "mktemp": "printf '%s\\n' \"$HOME/installer-temp\"\n",
        "rm": "exit 0\n",
        "env": "if [ \"$1\" = bash ]; then shift; exec /bin/bash \"$@\"; fi\nexit 1\n",
        "bash": "exec -a bash /bin/bash \"$@\"\n",
    }
    for name, body in stubs.items():
        stub = stub_dir / name
        stub.write_text(f"#!/bin/bash\n{body}", encoding="utf-8")
        stub.chmod(0o755)
    return stub_dir


def _run_real_installer(tmp_path, mode):
    home = tmp_path / "home"
    home.mkdir()
    run_dir = tmp_path / "unrelated-cwd"
    run_dir.mkdir()
    (run_dir / "pyproject.toml").write_text(
        '[project]\nname = "not-tokenwell"\n', encoding="utf-8"
    )
    stub_dir = _installer_stub_path(tmp_path)
    env = {"HOME": str(home), "PATH": str(stub_dir)}
    bash = shutil.which("bash")
    assert bash is not None

    if mode == "bash-stdin":
        command = ["bash"]
        input_data = (ROOT / "install.sh").read_bytes()
    elif mode == "cat-pipe":
        command = [
            "/bin/sh", "-c",
            f"/bin/cat {shlex.quote(str(ROOT / 'install.sh'))} | bash",
        ]
        input_data = None
    elif mode == "bash-file":
        command = [bash, str(ROOT / "install.sh")]
        input_data = None
    else:
        command = [str(ROOT / "install.sh")]
        input_data = None

    return subprocess.run(
        command,
        cwd=run_dir,
        env=env,
        input=input_data,
        capture_output=True,
        text=False,
    )


@pytest.mark.parametrize("mode", ["bash-stdin", "cat-pipe"])
def test_piped_installer_clones_instead_of_using_unrelated_cwd(tmp_path, mode):
    result = _run_real_installer(tmp_path, mode)

    assert result.returncode == 1
    assert b"Tokenwell installer" in result.stdout
    assert b" git" in result.stderr


@pytest.mark.parametrize("mode", ["bash-file", "direct-file"])
def test_file_installer_uses_its_own_checkout_from_unrelated_cwd(tmp_path, mode):
    result = _run_real_installer(tmp_path, mode)

    assert result.returncode == 1
    assert b"Tokenwell installer" in result.stdout
    assert b"Missing required command(s):" in result.stderr
    assert b" git" not in result.stderr


@pytest.fixture
def systemctl_stub(tmp_path):
    calls = tmp_path / "systemctl.calls"
    stub = tmp_path / "systemctl"
    stub.write_text(
        "#!/usr/bin/env bash\n"
        "printf '%s\\n' \"$*\" >> \"$SYSTEMCTL_CALLS\"\n"
        "exit 0\n",
        encoding="utf-8",
    )
    stub.chmod(0o755)
    uname = tmp_path / "uname"
    uname.write_text(
        "#!/usr/bin/env bash\n"
        "printf '%s\\n' Linux\n",
        encoding="utf-8",
    )
    uname.chmod(0o755)
    return stub, calls


def _run_restore(tmp_path, layout, systemctl_stub):
    home = tmp_path / "home"
    home.mkdir()
    legacy = home / ".claude-unlimited"
    new = home / ".tokenwell"
    if layout in ("legacy", "both", "legacy-without-db"):
        legacy.mkdir()
    if layout in ("legacy", "both"):
        (legacy / "claude_unlimited.db").write_bytes(b"legacy")
    if layout == "legacy-without-db":
        (legacy / "marker").write_text("legacy", encoding="utf-8")
    if layout in ("symlink", "both", "legacy-without-db"):
        new.mkdir()
        (new / "tokenwell.db").write_bytes(b"new")
    if layout == "symlink":
        legacy.symlink_to(new, target_is_directory=True)

    clone = tmp_path / "clone"
    clone.mkdir()
    (clone / "marker").write_text("remove", encoding="utf-8")
    stub, calls = systemctl_stub
    env = os.environ.copy()
    env.update({
        "HOME": str(home),
        "PATH": str(stub.parent) + os.pathsep + env["PATH"],
        "SYSTEMCTL_CALLS": str(calls),
    })
    command = """
set -euo pipefail
source "$INSTALL_SCRIPT"
LEGACY_SERVICE_STOPPED=1
CLONED="$CLONE_DIR"
on_exit
"""
    return subprocess.run(
        ["bash", "-c", command],
        cwd=ROOT,
        env={**env, "INSTALL_SCRIPT": str(ROOT / "install.sh"), "CLONE_DIR": str(clone)},
        capture_output=True,
        text=True,
    ), calls, clone


@pytest.mark.parametrize(
    ("layout", "should_start", "should_report_migrated"),
    [
        ("legacy", True, False),
        ("symlink", False, True),
        ("both", True, False),
        ("legacy-without-db", False, True),
    ],
)
def test_install_restore_trap_handles_legacy_layouts(
    tmp_path, systemctl_stub, layout, should_start, should_report_migrated
):
    result, calls, clone = _run_restore(tmp_path, layout, systemctl_stub)

    assert result.returncode == 0, result.stderr
    assert not clone.exists()
    call_text = calls.read_text(encoding="utf-8") if calls.exists() else ""
    assert ("--user start claude-unlimited.service" in call_text) is should_start
    assert ("Legacy data has been migrated" in result.stderr) is should_report_migrated
