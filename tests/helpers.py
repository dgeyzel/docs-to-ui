import io
import stat
import zipfile
from pathlib import Path

import pytest
from d2u.sources.bundle import SourceBundle, SourceFile
from d2u.telemetry.backends.base import TraceBackend

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def generated_operation(**fields: object) -> dict[str, object]:
    """A `GeneratedOperation` as JSON, with every field not given left empty."""
    empty: dict[str, object] = {
        "method": None,
        "path": None,
        "qualified_name": None,
        "description_md": "",
        "params": [],
        "returns": None,
        "examples": [],
        "source_line": None,
        "source_path": None,
    }
    return empty | fields


def read_fixture(relative_path: str) -> str:
    return (FIXTURES_DIR / relative_path).read_text(encoding="utf-8")


def bundle_of(path: str, text: str) -> SourceBundle:
    return SourceBundle(files=[SourceFile(path=path, text=text)], origin="file")


def make_zip(
    entries: dict[str, bytes | str], *, symlinks: tuple[str, ...] = (), level: int = 6
) -> bytes:
    """Build a zip in memory. Names are written exactly as given."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(
        buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=level
    ) as archive:
        for name, content in entries.items():
            data = content.encode("utf-8") if isinstance(content, str) else content
            info = zipfile.ZipInfo(name)
            info.compress_type = zipfile.ZIP_DEFLATED
            if name in symlinks:
                info.external_attr = (stat.S_IFLNK | 0o777) << 16
            archive.writestr(info, data)
    return buffer.getvalue()


def bundle_from_dir(directory: Path, *, origin: str = "zip") -> SourceBundle:
    """A bundle of every file under a fixtures directory, with relative paths."""
    files = [
        SourceFile(
            path=path.relative_to(directory).as_posix(),
            text=path.read_text(encoding="utf-8"),
        )
        for path in sorted(directory.rglob("*"))
        if path.is_file()
    ]
    return SourceBundle(files=files, origin=origin)  # ty: ignore[invalid-argument-type]


def zip_dir(directory: Path, *, prefix: str = "") -> bytes:
    """Zip a fixtures directory, optionally under a top-level folder."""
    return make_zip(
        {
            f"{prefix}{path.relative_to(directory).as_posix()}": path.read_bytes()
            for path in sorted(directory.rglob("*"))
            if path.is_file()
        }
    )


def activate_fake_model() -> None:
    """Register the fake model (if needed) and make it the active model."""
    from d2u.registry.models import ModelConfig, RuntimeSettings

    model, _ = ModelConfig.query.get_or_create(
        name="Fake", defaults={"litellm_model": "fake", "max_input_tokens": 1_000_000}
    )
    runtime = RuntimeSettings.load()
    runtime.active_model = model
    runtime.update()


def use_trace_backends(
    monkeypatch: pytest.MonkeyPatch,
    backends: list[TraceBackend],
    *,
    selected: set[str] | None = None,
) -> None:
    """Attach backends as if at startup, and select them (all by default).

    Tests run with TELEMETRY_EXPORT_ENABLED off, so no backend is attached
    unless a test does it here.
    """
    from d2u.telemetry import config
    from d2u.telemetry.routing import SelectionCache

    names = frozenset(selected if selected is not None else [b.name for b in backends])
    monkeypatch.setattr(config, "_available", {b.name: b for b in backends})
    monkeypatch.setattr(config, "_selection", SelectionCache(lambda: names, ttl_s=0))
