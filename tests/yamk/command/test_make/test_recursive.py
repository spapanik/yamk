from __future__ import annotations

import os
from typing import TYPE_CHECKING
from unittest import mock

import pytest

from yamk.lib.utils import Recipe, parse_requirement

from tests.helpers import get_make_command, runner_exit_success

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("directory_recipe", "expected"),
    [
        ("", ["build config src"]),
        (
            "[src]\nexists_only = true\nrecursive = true",
            ["build config src", "build inherited"],
        ),
    ],
)
@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_shared_directory(
    runner: mock.MagicMock, tmp_path: Path, directory_recipe: str, expected: list[str]
) -> None:
    cookbook = tmp_path / "cookbook.toml"
    cookbook.write_text(
        """
["$globals"]
version = "8.1"

[all]
phony = true
requires = ["deep", "shallow", "inherited"]

[deep]
vars = { source = "src" }
requires = ["config", { target = "${source}", recursive = true }]
commands = ["build ${.requirements}"]

[shallow]
requires = [{ target = "src", recursive = false }]
commands = ["build shallow"]

[inherited]
requires = ["src"]
commands = ["build inherited"]
"""
        + directory_recipe,
        encoding="utf-8",
    )
    nested = tmp_path / "src" / "nested"
    nested.mkdir(parents=True)
    source = nested / "input"
    source.touch()
    os.utime(source, (3, 3))
    for directory in (nested, nested.parent):
        os.utime(directory, (1, 1))
    for name in ("config", "deep", "shallow", "inherited"):
        path = tmp_path / name
        path.touch()
        os.utime(path, (2, 2))

    get_make_command(target="all", cookbook=cookbook).make()

    assert [call.args[0] for call in runner.call_args_list] == expected


@pytest.mark.parametrize(
    ("value", "error", "message"),
    [
        ({"recursive": True}, TypeError, "target"),
        ({"target": 42}, TypeError, "target"),
        ({"target": "src", "recusive": True}, ValueError, "recusive"),
        ({"target": "src", "recursive": "false"}, TypeError, "boolean"),
    ],
)
def test_invalid_requirement(
    value: object, error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        parse_requirement(value)


def test_requirement_name_is_expanded_once(tmp_path: Path) -> None:
    recipe = Recipe(
        "output",
        {
            "requires": [{"target": "$${literal}"}],
            "commands": ["build ${.requirements:0}"],
        },
        tmp_path,
        {},
        {},
        extra=[],
        specified=True,
    )
    assert recipe.commands == ["build ${literal}"]


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_duplicate_requirement_keeps_first_setting(
    runner: mock.MagicMock, tmp_path: Path
) -> None:
    cookbook = tmp_path / "cookbook.yaml"
    cookbook.write_text(
        """
$globals:
  version: "8.1"
output:
  requires:
    - {target: src, recursive: true}
    - src
  commands: [build]
""",
        encoding="utf-8",
    )
    directory = tmp_path / "src"
    directory.mkdir()
    (directory / "input").touch()
    os.utime(directory, (1, 1))
    output = tmp_path / "output"
    output.touch()
    os.utime(output, (2, 2))

    command = get_make_command(target="output", cookbook=cookbook)
    with pytest.warns(RuntimeWarning, match="included twice"):
        command.make()
    runner.assert_called_once_with("build", **command.subprocess_kwargs)
