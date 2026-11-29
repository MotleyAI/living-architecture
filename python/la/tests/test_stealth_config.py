"""la's stealth config: the stealth file loaded through trmv's resolver, its refusals, and the private store's id and
path."""

import hashlib
import subprocess
from pathlib import Path

import pytest

from living_architecture import config
from living_architecture.config import ConfigError, la_view, load_config, openspec_store_id


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path.resolve() / "repo"
    root.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True, capture_output=True)
    return root


def _stealth(repo: Path, text: str) -> Path:
    path = repo / ".git" / "living-architecture" / "living-architecture.yaml"
    _write(path, "format: 0.14.0\n" + text)
    return path


def test_store_id_is_la_and_twelve_hex_digits_of_the_path_digest() -> None:
    assert openspec_store_id(Path("/x/.git/living-architecture")) == "la-e9f5a185b6df"


def test_store_id_follows_the_stealth_dir(tmp_path: Path) -> None:
    path = tmp_path.resolve() / ".git" / "living-architecture"
    expected = "la-" + hashlib.sha256(str(path).encode("utf-8")).hexdigest()[:12]
    assert openspec_store_id(path) == expected


STORE_ID = "la-0123456789ab"
HOME_STORE = f"/h/.local/share/living-architecture/openspec/{STORE_ID}"
WINDOWS_HOME_STORE = rf"C:\Users\u\AppData\Local\living-architecture\openspec\{STORE_ID}"


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        ({"XDG_DATA_HOME": "/d"}, f"/d/living-architecture/openspec/{STORE_ID}"),
        ({}, HOME_STORE),
        ({"XDG_DATA_HOME": ""}, HOME_STORE),
        ({"XDG_DATA_HOME": "data"}, HOME_STORE),
        ({"XDG_DATA_HOME": "//d/./x/../data"}, f"/d/data/living-architecture/openspec/{STORE_ID}"),
    ],
    ids=["absolute", "unset", "empty", "relative", "unnormalized"],
)
def test_store_path_follows_xdg_data_home(env: dict[str, str], expected: str) -> None:
    assert config.openspec_store_path(STORE_ID, env, "/h", windows=False) == expected


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        ({"LOCALAPPDATA": r"D:\data"}, rf"D:\data\living-architecture\openspec\{STORE_ID}"),
        ({}, WINDOWS_HOME_STORE),
        ({"LOCALAPPDATA": ""}, WINDOWS_HOME_STORE),
        ({"LOCALAPPDATA": "data"}, WINDOWS_HOME_STORE),
        ({"LOCALAPPDATA": r"\data"}, WINDOWS_HOME_STORE),
        ({"LOCALAPPDATA": r"1:\data"}, WINDOWS_HOME_STORE),
        ({"LOCALAPPDATA": r"\\srv"}, WINDOWS_HOME_STORE),
        ({"LOCALAPPDATA": "D:/x/../data"}, rf"D:\data\living-architecture\openspec\{STORE_ID}"),
        ({"LOCALAPPDATA": r"\\srv\share"}, rf"\\srv\share\living-architecture\openspec\{STORE_ID}"),
    ],
    ids=["absolute", "unset", "empty", "relative", "drive-relative", "non-letter-drive", "incomplete-unc", "unnormalized",
         "unc"],
)
def test_store_path_follows_localappdata_on_windows(env: dict[str, str], expected: str) -> None:
    assert config.openspec_store_path(STORE_ID, env, r"C:\Users\u", windows=True) == expected


def test_linked_worktree_shares_the_store_path(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _stealth(repo, "openspec: true\n")
    linked = repo.parent / "wt"
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    for argv in (["commit", "-q", "--allow-empty", "-m", "init"], ["worktree", "add", "-q", "-b", "feat", str(linked)]):
        subprocess.run(["git", *identity, *argv], cwd=repo, check=True, capture_output=True)
    monkeypatch.setenv("XDG_DATA_HOME", "/d")
    store_id = openspec_store_id(repo / ".git" / "living-architecture")
    paths = [la_view(root).derived["openspec_store_path"] for root in (repo, linked)]
    assert paths == [f"/d/living-architecture/openspec/{store_id}"] * 2


def test_the_stealth_file_is_loaded(repo: Path) -> None:
    _stealth(repo, "tracker: none\n")
    assert load_config(repo).tracker == "none"


def test_local_file_is_refused_in_stealth(repo: Path) -> None:
    _stealth(repo, "tracker: none\n")
    _write(repo / "living-architecture.local.yaml", "tracker: github\n")
    with pytest.raises(ConfigError, match="living-architecture.local.yaml"):
        load_config(repo)


def test_architecture_is_refused_in_stealth(repo: Path) -> None:
    path = _stealth(repo, "architecture: true\n")
    with pytest.raises(ConfigError, match="architecture") as exc:
        load_config(repo)
    assert str(path) in str(exc.value)


def test_core_leak_token_is_refused(repo: Path) -> None:
    _stealth(repo, "leaks: {allow: [trmv]}\n")
    with pytest.raises(ConfigError, match="trmv"):
        load_config(repo)


def test_waivable_leak_token_is_allowed(repo: Path) -> None:
    _stealth(repo, "leaks: {allow: [arc42, pr-plan]}\n")
    assert load_config(repo).leaks.allow == ["arc42", "pr-plan"]


def test_leaks_in_a_root_file_is_refused(repo: Path) -> None:
    _write(repo / "living-architecture.yaml", "format: 0.14.0\nleaks: {allow: [arc42]}\n")
    with pytest.raises(ConfigError, match="leaks"):
        load_config(repo)
