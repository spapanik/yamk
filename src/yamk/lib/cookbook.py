from __future__ import annotations

from os import R_OK, access
from stat import S_ISREG
from typing import TYPE_CHECKING, Any, Literal

from dj_settings import ConfigParser
from dj_settings.lib.utils import deep_merge

from yamk.__version__ import __version__
from yamk.lib.utils import Version

if TYPE_CHECKING:
    from pathlib import Path


def load_cookbook(
    path: Path, cookbook_type: Literal["json", "yaml", "toml"] | None
) -> tuple[dict[str, Any], Version]:
    data = ConfigParser(path, force_type=cookbook_type).data
    try:
        version = data["$globals"]["version"]
    except KeyError:
        msg = "This cookbook is missing the required $globals.version"
        raise RuntimeError(msg) from None
    required = _check_version(version)
    return _merge_includes(path, data), required


def _check_version(value: str) -> Version:
    version = Version.from_string(value)
    if version > Version.from_string(__version__):
        msg = f"This cookbook requires an yamk >= v{version}"
        raise RuntimeError(msg)
    return version


def _parse_include(entry: object) -> tuple[str, bool]:
    if isinstance(entry, str):
        entry = {"cookbook": entry}
    if isinstance(entry, dict) and entry.keys() <= {"cookbook", "allow_missing"}:
        name = entry.get("cookbook")
        optional = entry.get("allow_missing", False)
        if isinstance(name, str) and name and isinstance(optional, bool):
            return name, optional
    msg = f"Invalid $globals.includes entry: {entry!r}"
    raise ValueError(msg)


def _read_include(path: Path, *, optional: bool) -> dict[str, Any] | None:
    # ConfigParser silently skips missing and unreadable files.
    try:
        mode = path.stat().st_mode
    except FileNotFoundError:
        if optional:
            return None
        raise
    if not S_ISREG(mode):
        msg = f"Expected a cookbook file: {path}"
        raise ValueError(msg)
    if not access(path, R_OK):
        msg = f"Cannot read included cookbook: {path}"
        raise PermissionError(msg)

    data = ConfigParser(path).data
    settings = data.get("$globals", {})
    if "version" in settings:
        _check_version(settings["version"])
    return data


def _merge_includes(
    path: Path, data: dict[str, Any], parents: tuple[Path, ...] = ()
) -> dict[str, Any]:
    includes = data.get("$globals", {}).pop("includes", [])
    if not isinstance(includes, list):
        msg = f"$globals.includes must be a list in {path}"
        raise TypeError(msg)
    if not includes:
        return data

    # Track ancestors only, since siblings can include the same cookbook.
    chain = (*parents, path.resolve())
    layers = []
    for entry in includes:
        name, optional = _parse_include(entry)
        child = path.parent / name
        if child.resolve() in chain:
            msg = f"Circular cookbook include: {child}"
            raise ValueError(msg)
        included = _read_include(child, optional=optional)
        if included is not None:
            layers.append(_merge_includes(child, included, chain))

    # Use the same precedence and array replacement rules as .d overrides.
    return deep_merge(*layers, data)
