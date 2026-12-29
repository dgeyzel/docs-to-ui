import io
import tarfile
import zipfile
from pathlib import Path

import pytest
from d2u.schemas.gold import GOLD_SPLITS
from d2u.sources.exceptions import InputError

from scripts.build_python_gold_set import (
    REPOS,
    SLICES,
    SYNTHETIC_DIR,
    SYNTHETIC_SPLITS,
    BuildError,
    Repo,
    build_example,
    fetch_tarball,
    perturb,
    raw_input_for,
    read_tar_files,
    synthetic_examples,
)

MODULE = '''\
"""Sending requests."""

from client import request


def request(url: str, params: dict | None = None) -> str:
    """Sends a GET request.

    Use ``request`` or call ``request(url)``; see :func:`request`.

    :param params: Query parameters.
    """
    # request is the low-level entry point
    return session.request(url, params=params)
'''


def tarball(files: dict[str, str], top: str = "project-abc123") -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for path, text in files.items():
            data = text.encode("utf-8")
            info = tarfile.TarInfo(f"{top}/{path}")
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def test_perturb_renames_code_and_code_references_in_docstrings() -> None:
    result = perturb(
        MODULE, renames={"request": "send", "params": "query"}, replacements=()
    )

    assert "from client import send" in result
    assert "def send(url: str, query: dict | None = None)" in result
    assert "Use ``send`` or call ``send(url)``; see :func:`send`." in result
    assert ":param query:" in result
    assert "# send is the low-level entry point" in result
    assert "session.send(url, query=query)" in result


def test_perturb_leaves_prose_alone() -> None:
    result = perturb(MODULE, renames={"request": "send"}, replacements=())

    assert "Sends a GET request." in result
    assert '"""Sending requests."""' in result


def test_perturb_applies_replacements_after_renames() -> None:
    result = perturb(
        "def f(salt_length: int = 16) -> None: ...\n",
        renames={"salt_length": "salt_size"},
        replacements=(("salt_size: int = 16", "salt_size: int = 24"),),
    )

    assert result == "def f(salt_size: int = 24) -> None: ...\n"


def test_perturb_rejects_a_replacement_that_does_not_occur() -> None:
    with pytest.raises(BuildError, match="replacement text not found"):
        perturb("x = 1\n", renames={}, replacements=(("y = 2", "y = 3"),))


def test_read_tar_files_reads_paths_under_the_top_level_folder() -> None:
    data = tarball(
        {"src/pkg/a.py": "A = 1\n", "src/pkg/b.py": "B = 2\n", "README.md": "hi\n"}
    )

    assert read_tar_files(data, ("src/pkg/b.py", "src/pkg/a.py")) == {
        "src/pkg/b.py": "B = 2\n",
        "src/pkg/a.py": "A = 1\n",
    }


def test_read_tar_files_reports_missing_paths() -> None:
    data = tarball({"pkg/a.py": "A = 1\n"})

    with pytest.raises(BuildError, match="pkg/missing.py"):
        read_tar_files(data, ("pkg/a.py", "pkg/missing.py"))


def test_fetch_tarball_reads_the_cache_without_downloading(tmp_path: Path) -> None:
    repo = Repo("owner/project", "1.0", "abc123", "MIT", "train")
    (tmp_path / "owner__project-abc123.tar.gz").write_bytes(b"cached")

    assert fetch_tarball(repo, tmp_path) == b"cached"


def test_raw_input_for_one_file_is_an_upload_of_that_file() -> None:
    raw = raw_input_for({"src/pkg/mod.py": "X = 1\n"})

    assert (raw.origin, raw.filename, raw.language) == ("file", "mod.py", "python")
    assert raw.data == b"X = 1\n"


def test_raw_input_for_several_files_is_a_zip_keeping_their_paths() -> None:
    raw = raw_input_for({"pkg/__init__.py": "", "pkg/mod.py": "X = 1\n"})

    assert raw.origin == "zip"
    with zipfile.ZipFile(io.BytesIO(raw.data)) as archive:
        assert archive.namelist() == ["pkg/__init__.py", "pkg/mod.py"]


def test_build_example_seeds_a_draft_from_the_parser() -> None:
    example = build_example(
        files={
            "src/acme/__init__.py": "from acme.core import add\n\n__all__ = ['add']\n",
            "src/acme/core.py": 'def add(a: int, b: int) -> int:\n    """Add."""\n    return a + b\n',
            "tests/test_core.py": "def test_add() -> None: ...\n",
        },
        split="dev",
        notes="note",
    )

    assert (example.split, example.status, example.notes) == ("dev", "draft", "note")
    assert example.expected.strategy == "parser"
    assert [op.id for op in example.expected.surface.operations] == ["acme.add"]
    assert set(example.input.files) == {"src/acme/__init__.py", "src/acme/core.py"}


def test_build_example_rejects_input_without_public_operations() -> None:
    with pytest.raises(InputError, match="No public functions or classes"):
        build_example(
            files={"mod.py": "def _hidden() -> None: ...\n"}, split="train", notes=""
        )


def test_every_synthetic_input_builds() -> None:
    examples = synthetic_examples()

    folders = sorted(path.name for path in SYNTHETIC_DIR.iterdir() if path.is_dir())
    assert len(examples) == len(folders)
    assert all(example.expected.surface.operations for example in examples)
    assert set(SYNTHETIC_SPLITS) <= set(folders)


def test_slices_name_known_repos_with_unique_ids() -> None:
    assert {item.repo for item in SLICES} <= set(REPOS)
    assert len({item.id for item in SLICES}) == len(SLICES)
    assert all(repo.split in GOLD_SPLITS for repo in REPOS.values())
