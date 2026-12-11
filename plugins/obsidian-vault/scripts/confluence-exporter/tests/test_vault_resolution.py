"""The vault ladder exists twice — once in Python for the CLI, once in
`scripts/resolve-vault.sh` for the skills and agents. These tests pin the Python
behaviour and then assert the shell copy agrees, so the two cannot drift apart.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from confluence_sync.config import SpaceConfig, primary_vault, resolve_vault, vault_root

# A minimal PATH, plus the directory of the running interpreter: the resolver reads the JSON
# settings files with python3, which some images keep in /usr/local/bin rather than /usr/bin.
SHELL_PATH = f"{Path(sys.executable).parent}:/usr/bin:/bin"

RESOLVER = Path(__file__).resolve().parents[2] / "resolve-vault.sh"

CONFIG_YAML = """\
space: DOCS
space_id: "100000001"
base_url: https://example.atlassian.net/wiki
"""


def write_config(tmp_path: Path, extra: str = "") -> Path:
    config = tmp_path / "DOCS.yaml"
    config.write_text(CONFIG_YAML + extra, encoding="utf-8")
    return config


# --- the root ladder ---------------------------------------------------------


def test_root_comes_from_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("OBSIDIAN_VAULT_ROOT", str(tmp_path / "vaults"))
    monkeypatch.delenv("OBSIDIAN_VAULT_PATH", raising=False)
    assert vault_root() == tmp_path / "vaults"


def test_vault_path_stands_in_for_root(monkeypatch, tmp_path):
    """A machine configured the old way keeps working: PATH's parent is the root."""
    monkeypatch.delenv("OBSIDIAN_VAULT_ROOT", raising=False)
    monkeypatch.setenv("OBSIDIAN_VAULT_PATH", str(tmp_path / "vaults" / "main-vault"))
    assert vault_root() == tmp_path / "vaults"


def test_root_wins_over_vault_path(monkeypatch, tmp_path):
    monkeypatch.setenv("OBSIDIAN_VAULT_ROOT", str(tmp_path / "explicit"))
    monkeypatch.setenv("OBSIDIAN_VAULT_PATH", str(tmp_path / "other" / "main-vault"))
    assert vault_root() == tmp_path / "explicit"


def test_root_falls_back_to_the_project_env_file(monkeypatch, tmp_path):
    monkeypatch.delenv("OBSIDIAN_VAULT_ROOT", raising=False)
    monkeypatch.delenv("OBSIDIAN_VAULT_PATH", raising=False)
    (tmp_path / ".env").write_text(f"OBSIDIAN_VAULT_ROOT={tmp_path / 'from-env-file'}\n")
    monkeypatch.chdir(tmp_path)
    assert vault_root() == tmp_path / "from-env-file"


def test_root_is_none_when_nothing_is_configured(monkeypatch, tmp_path):
    monkeypatch.delenv("OBSIDIAN_VAULT_ROOT", raising=False)
    monkeypatch.delenv("OBSIDIAN_VAULT_PATH", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "nohome"))
    monkeypatch.chdir(tmp_path)
    assert vault_root() is None


# --- the config key ----------------------------------------------------------


def test_absolute_vault_key_still_wins(monkeypatch, tmp_path):
    """Every config written before the root existed must keep working untouched."""
    monkeypatch.setenv("OBSIDIAN_VAULT_ROOT", str(tmp_path / "ignored"))
    pinned = tmp_path / "somewhere" / "else"
    config = SpaceConfig.load(write_config(tmp_path, f"vault: {pinned}\n"))
    assert config.vault == pinned


def test_relative_vault_key_resolves_under_the_root(monkeypatch, tmp_path):
    monkeypatch.setenv("OBSIDIAN_VAULT_ROOT", str(tmp_path / "vaults"))
    config = SpaceConfig.load(write_config(tmp_path, "vault: confluence-DOCS\n"))
    assert config.vault == tmp_path / "vaults" / "confluence-DOCS"


def test_absent_vault_key_uses_the_conventional_name(monkeypatch, tmp_path):
    monkeypatch.setenv("OBSIDIAN_VAULT_ROOT", str(tmp_path / "vaults"))
    config = SpaceConfig.load(write_config(tmp_path))
    assert config.vault == tmp_path / "vaults" / "confluence-DOCS"


def test_unresolvable_vault_names_the_fix(monkeypatch, tmp_path):
    monkeypatch.delenv("OBSIDIAN_VAULT_ROOT", raising=False)
    monkeypatch.delenv("OBSIDIAN_VAULT_PATH", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "nohome"))
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError, match="OBSIDIAN_VAULT_ROOT"):
        resolve_vault("DOCS", None, tmp_path / "DOCS.yaml")


# --- parity with the shell resolver ------------------------------------------


VAULT_KEYS = ("OBSIDIAN_VAULT_ROOT", "OBSIDIAN_VAULT_PATH", "OBSIDIAN_VAULT_NAME")


def _same_env_for_python(monkeypatch, tmp_path, env):
    for key in VAULT_KEYS:
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        if key in VAULT_KEYS:
            monkeypatch.setenv(key, value)
    monkeypatch.setenv("HOME", str(tmp_path / "nohome"))
    monkeypatch.chdir(tmp_path)


@pytest.mark.skipif(not shutil.which("bash"), reason="bash not available")
@pytest.mark.parametrize(
    "settings,name",
    [
        ({"OBSIDIAN_VAULT_ROOT": "vaults", "OBSIDIAN_VAULT_NAME": "main-vault"}, None),
        ({"OBSIDIAN_VAULT_PATH": "vaults/main-vault"}, None),
        ({"OBSIDIAN_VAULT_ROOT": "vaults"}, "confluence-DOCS"),
        ({"OBSIDIAN_VAULT_PATH": "vaults/main-vault"}, "confluence-DOCS"),
    ],
)
def test_shell_resolver_agrees_with_python(monkeypatch, tmp_path, settings, name):
    """The two implementations must land on the same path for the same input."""
    assert RESOLVER.exists(), f"resolver missing at {RESOLVER}"

    root = tmp_path / "vaults"
    (root / (name or "main-vault")).mkdir(parents=True)
    env = {"PATH": SHELL_PATH, "HOME": str(tmp_path / "nohome")}
    for key, value in settings.items():
        env[key] = value if key == "OBSIDIAN_VAULT_NAME" else str(tmp_path / value)

    result = subprocess.run(
        ["bash", str(RESOLVER), *([name] if name else [])],
        capture_output=True, text=True, env=env, cwd=tmp_path,
    )
    expected = root / (name or "main-vault")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == str(expected)

    # Give the Python half the identical environment, or this compares nothing.
    _same_env_for_python(monkeypatch, tmp_path, env)
    if name:
        assert resolve_vault("DOCS", name, tmp_path / "DOCS.yaml") == expected
    else:
        assert primary_vault() == expected


@pytest.mark.skipif(not shutil.which("bash"), reason="bash not available")
def test_root_alone_names_no_primary_vault(monkeypatch, tmp_path):
    """No built-in vault name: a root without OBSIDIAN_VAULT_NAME is a question, not a guess."""
    (tmp_path / "vaults").mkdir()
    env = {"PATH": SHELL_PATH, "HOME": str(tmp_path / "nohome"), "OBSIDIAN_VAULT_ROOT": str(tmp_path / "vaults")}
    result = subprocess.run(["bash", str(RESOLVER)], capture_output=True, text=True, env=env, cwd=tmp_path)
    assert result.returncode == 2
    _same_env_for_python(monkeypatch, tmp_path, env)
    assert primary_vault() is None


@pytest.mark.skipif(not shutil.which("bash"), reason="bash not available")
def test_shell_resolver_exits_2_with_nothing_configured(tmp_path):
    """Exit 2 is the signal to ask the user, and both halves rely on it."""
    env = {"PATH": SHELL_PATH, "HOME": str(tmp_path / "nohome")}
    result = subprocess.run(
        ["bash", str(RESOLVER)], capture_output=True, text=True, env=env, cwd=tmp_path
    )
    assert result.returncode == 2
    assert "no vault configured" in result.stderr


@pytest.mark.skipif(not shutil.which("bash"), reason="bash not available")
def test_shell_resolver_exits_3_when_the_directory_is_missing(tmp_path):
    env = {
        "PATH": SHELL_PATH,
        "HOME": str(tmp_path / "nohome"),
        "OBSIDIAN_VAULT_ROOT": str(tmp_path / "vaults"),
    }
    result = subprocess.run(
        ["bash", str(RESOLVER), "confluence-GONE"],
        capture_output=True, text=True, env=env, cwd=tmp_path,
    )
    assert result.returncode == 3
    assert result.stdout.strip() == str(tmp_path / "vaults" / "confluence-GONE")


# --- the user settings files, both halves --------------------------------------


def _shell(tmp_path: Path, home: Path, *args: str) -> subprocess.CompletedProcess:
    env = {"PATH": SHELL_PATH, "HOME": str(home)}
    return subprocess.run(["bash", str(RESOLVER), *args], capture_output=True, text=True,
                          env=env, cwd=tmp_path)


def _python_home(monkeypatch, tmp_path: Path, home: Path) -> None:
    for key in (*VAULT_KEYS, "AI_CONFIG_HOME"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.chdir(tmp_path)


@pytest.mark.skipif(not shutil.which("bash"), reason="bash not available")
def test_both_halves_read_the_marketplace_settings_file(monkeypatch, tmp_path):
    vault = tmp_path / "vaults" / "main-vault"
    vault.mkdir(parents=True)
    home = tmp_path / "home"
    settings = home / ".config" / "ai" / "scouting" / "config.json"
    settings.parent.mkdir(parents=True)
    settings.write_text(f'{{"OBSIDIAN_VAULT_PATH": "{vault}"}}')

    result = _shell(tmp_path, home)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == str(vault)
    _python_home(monkeypatch, tmp_path, home)
    assert primary_vault() == vault


@pytest.mark.skipif(not shutil.which("bash"), reason="bash not available")
def test_the_plugin_settings_file_wins_over_the_marketplace_one(monkeypatch, tmp_path):
    home = tmp_path / "home"
    base = home / ".config" / "ai" / "scouting"
    (base / "obsidian-vault").mkdir(parents=True)
    (base / "config.json").write_text('{"CONFLUENCE_SYNC_PROJECT": "/from/marketplace"}')
    (base / "obsidian-vault" / "config.json").write_text('{"CONFLUENCE_SYNC_PROJECT": "/from/plugin"}')

    result = _shell(tmp_path, home, "--key", "CONFLUENCE_SYNC_PROJECT")
    assert result.stdout.strip() == "/from/plugin"
    _python_home(monkeypatch, tmp_path, home)
    from confluence_sync.config import lookup_setting

    assert lookup_setting("CONFLUENCE_SYNC_PROJECT", None, None) == "/from/plugin"


@pytest.mark.skipif(not shutil.which("bash"), reason="bash not available")
def test_the_former_dotenv_is_read_only_without_a_settings_file(monkeypatch, tmp_path, capsys):
    vault = tmp_path / "vaults" / "main-vault"
    vault.mkdir(parents=True)
    home = tmp_path / "home"
    former = home / ".config" / "scouting-marketplace" / ".env"
    former.parent.mkdir(parents=True)
    former.write_text(f"OBSIDIAN_VAULT_PATH={vault}\n")

    result = _shell(tmp_path, home)
    assert result.stdout.strip() == str(vault)
    assert "deprecated" in result.stderr
    _python_home(monkeypatch, tmp_path, home)
    assert primary_vault() == vault
    assert "deprecated" in capsys.readouterr().err

    settings = home / ".config" / "ai" / "scouting" / "config.json"
    settings.parent.mkdir(parents=True)
    settings.write_text("{}")
    assert _shell(tmp_path, home).returncode == 2
    assert primary_vault() is None
