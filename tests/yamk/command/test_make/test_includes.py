import json
from pathlib import Path
from unittest import mock

import pytest

from tests.helpers import get_make_command, runner_exit_success


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_include_cookbooks(runner: mock.MagicMock, tmp_path: Path) -> None:
    cookbook = tmp_path / "project"
    cookbook.write_text(
        """
        ["$globals"]
        version = "8.1"
        includes = [
            "tasks/build.yaml",
            {cookbook = "test.json"},
            {cookbook = "local.toml", allow_missing = true},
        ]
        ["$globals".vars]
        project = "main"
        [check]
        requires = ["build"]
        """,
        encoding="utf-8",
    )
    tasks = tmp_path / "tasks"
    tasks.mkdir()
    (tasks / "build.yaml").write_text(
        "$globals:\n  includes: [defaults.toml]\n"
        "build:\n  phony: true\n  commands: [echo original]\n",
        encoding="utf-8",
    )
    (tasks / "defaults.toml").write_text(
        '["$globals".vars]\nproject = "default"\nmode = "debug"\n',
        encoding="utf-8",
    )
    overrides = tasks / "build.yaml.d"
    overrides.mkdir()
    (overrides / "01.yaml").write_text(
        'build:\n  commands: ["echo ${project} ${mode} ${flag}"]\n', encoding="utf-8"
    )
    (overrides / "02.yaml").write_text(
        "$globals:\n  vars:\n    flag: verbose\n", encoding="utf-8"
    )
    (tmp_path / "test.json").write_text(
        '{"$globals": {"vars": {"mode": "release"}},'
        ' "check": {"phony": true, "commands": ["echo check"]}}',
        encoding="utf-8",
    )

    command = get_make_command(target="check", cookbook=cookbook, cookbook_type="toml")
    command.make()
    assert runner.call_args_list == [
        mock.call("echo main release verbose", **command.subprocess_kwargs),
        mock.call("echo check", **command.subprocess_kwargs),
    ]


def test_optional_include_does_not_hide_missing_dependency(tmp_path: Path) -> None:
    cookbook = tmp_path / "cookbook.toml"
    cookbook.write_text(
        '["$globals"]\nversion = "8.1"\n'
        'includes = [{cookbook = "local.toml", allow_missing = true}]\n',
        encoding="utf-8",
    )
    (tmp_path / "local.toml").write_text(
        '["$globals"]\nincludes = ["missing.toml"]\n', encoding="utf-8"
    )
    with pytest.raises(FileNotFoundError, match=r"missing\.toml"):
        get_make_command(target="check", cookbook=cookbook)


def test_circular_include(tmp_path: Path) -> None:
    cookbook = tmp_path / "cookbook.yaml"
    cookbook.write_text(
        '$globals:\n  version: "8.1"\n  includes: [tasks/build.yaml]\n',
        encoding="utf-8",
    )
    tasks = tmp_path / "tasks"
    tasks.mkdir()
    (tasks / "build.yaml").write_text(
        "$globals:\n  includes: [../cookbook.yaml]\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match=r"Circular.*cookbook\.yaml"):
        get_make_command(target="check", cookbook=cookbook)


def test_shared_include(tmp_path: Path) -> None:
    cookbook = tmp_path / "cookbook.toml"
    cookbook.write_text(
        '["$globals"]\nversion = "8.1"\nincludes = ["one.toml", "two.toml"]\n',
        encoding="utf-8",
    )
    for name in ("one.toml", "two.toml"):
        (tmp_path / name).write_text(
            '["$globals"]\nincludes = ["common.toml"]\n', encoding="utf-8"
        )
    (tmp_path / "common.toml").write_text("[check]\nphony = true\n", encoding="utf-8")
    command = get_make_command(target="check", cookbook=cookbook)
    assert "check" in command.static_recipes


def test_includes_must_be_a_list(tmp_path: Path) -> None:
    cookbook = tmp_path / "cookbook.toml"
    cookbook.write_text(
        '["$globals"]\nversion = "8.1"\nincludes = "single.toml"\n',
        encoding="utf-8",
    )
    with pytest.raises(TypeError, match=r"\$globals\.includes must be a list"):
        get_make_command(target="check", cookbook=cookbook)


@pytest.mark.parametrize(
    "includes",
    [
        [42],
        [""],
        [{"cookbook": 42}],
        [{"cookbook": "a.toml", "allow_missing": "false"}],
        [{"path": "a.toml"}],
    ],
)
def test_invalid_includes(tmp_path: Path, includes: object) -> None:
    cookbook = tmp_path / "cookbook.json"
    cookbook.write_text(
        json.dumps({"$globals": {"version": "8.1", "includes": includes}}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match=r"\$globals\.includes"):
        get_make_command(target="check", cookbook=cookbook)


def test_include_newer_cookbook(tmp_path: Path) -> None:
    cookbook = tmp_path / "cookbook.yaml"
    cookbook.write_text(
        '$globals:\n  version: "8.1"\n  includes: [future.yaml]\n', encoding="utf-8"
    )
    (tmp_path / "future.yaml").write_text(
        '$globals:\n  version: "999.0"\n', encoding="utf-8"
    )
    with pytest.raises(RuntimeError, match="requires an yamk"):
        get_make_command(target="check", cookbook=cookbook)


def test_optional_include_is_a_directory(tmp_path: Path) -> None:
    cookbook = tmp_path / "cookbook.yaml"
    cookbook.write_text(
        '$globals:\n  version: "8.1"\n'
        "  includes: [{cookbook: local.yaml, allow_missing: true}]\n",
        encoding="utf-8",
    )
    (tmp_path / "local.yaml").mkdir()
    with pytest.raises(ValueError, match=r"Expected a cookbook file: .*local\.yaml"):
        get_make_command(target="check", cookbook=cookbook)


def test_unreadable_include(tmp_path: Path) -> None:
    cookbook = tmp_path / "cookbook.toml"
    cookbook.write_text(
        '["$globals"]\nversion = "8.1"\n'
        'includes = [{cookbook = "local.toml", allow_missing = true}]\n',
        encoding="utf-8",
    )
    (tmp_path / "local.toml").touch()
    with (
        mock.patch("yamk.lib.cookbook.access", return_value=False),
        pytest.raises(PermissionError, match=r"local\.toml"),
    ):
        get_make_command(target="check", cookbook=cookbook)
