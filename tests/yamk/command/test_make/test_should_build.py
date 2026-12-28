import os
from pathlib import Path
from unittest import mock

import pytest

from tests.helpers import get_make_command, runner_exit_success

COOKBOOK = "should_build.yaml"


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_make_with_phony_and_keep_ts_newer_requirement(runner: mock.MagicMock) -> None:
    target = "keep_ts"
    make_command = get_make_command(cookbook_name=COOKBOOK, target=target)
    make_command.phony_dir.mkdir(exist_ok=True)
    make_command.phony_dir.joinpath(target).touch()
    os.utime(make_command.phony_dir, times=(1, 3))
    os.utime(make_command.phony_dir.joinpath(target), times=(1, 2))
    make_command.make()
    assert runner.call_count == 1
    calls = [mock.call("ls", **make_command.subprocess_kwargs)]
    assert runner.call_args_list == calls


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_make_with_phony_and_keep_ts_older_requirement(runner: mock.MagicMock) -> None:
    target = "keep_ts"
    make_command = get_make_command(cookbook_name=COOKBOOK, target=target)
    make_command.phony_dir.mkdir(exist_ok=True)
    make_command.phony_dir.joinpath(target).touch()
    os.utime(make_command.phony_dir, times=(2, 3))
    os.utime(make_command.phony_dir.joinpath(target), times=(1, 5))
    make_command.make()
    assert runner.call_count == 0


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_make_with_phony_and_keep_ts_older_requirement_and_force(
    runner: mock.MagicMock,
) -> None:
    target = "keep_ts"
    make_command = get_make_command(
        cookbook_name=COOKBOOK, target=target, force_make=True
    )
    make_command.phony_dir.mkdir(exist_ok=True)
    make_command.phony_dir.joinpath(target).touch()
    os.utime(make_command.phony_dir, times=(2, 3))
    os.utime(make_command.phony_dir.joinpath(target), times=(1, 5))
    make_command.make()
    assert runner.call_count == 1
    calls = [mock.call("ls", **make_command.subprocess_kwargs)]
    assert runner.call_args_list == calls


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_make_with_phony_and_keep_ts_missing_ts(runner: mock.MagicMock) -> None:
    target = "keep_ts"
    make_command = get_make_command(cookbook_name=COOKBOOK, target=target)
    make_command.phony_dir.mkdir(exist_ok=True)
    make_command.phony_dir.joinpath(target).unlink(missing_ok=True)
    make_command.make()
    assert runner.call_count == 1
    calls = [mock.call("ls", **make_command.subprocess_kwargs)]
    assert runner.call_args_list == calls


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_make_with_exists_only_target_existing(runner: mock.MagicMock) -> None:
    target = "exists_only"
    make_command = get_make_command(cookbook_name=COOKBOOK, target=target)
    make_command = get_make_command(cookbook_name=COOKBOOK, target=target)
    make_command.base_dir.joinpath(target).touch()
    make_command.make()
    assert runner.call_count == 0


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_make_with_existence_command(runner: mock.MagicMock) -> None:
    make_command = get_make_command(cookbook_name=COOKBOOK, target="existence_command")
    make_command.make()
    assert runner.call_count == 2
    assert runner.call_args_list == [
        mock.call(
            "sub", capture_output=True, text=True, **make_command.subprocess_kwargs
        ),
        mock.call("ls", **make_command.subprocess_kwargs),
    ]


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_make_with_existence_command_dry_run(runner: mock.MagicMock) -> None:
    make_command = get_make_command(
        cookbook_name=COOKBOOK, target="existence_command", dry_run=True
    )
    make_command.make()
    assert runner.call_count == 0


@mock.patch("yamk.command.make.subprocess.run")
def test_check_command_with_unexpected_stderr(runner: mock.MagicMock) -> None:
    make_command = get_make_command(cookbook_name=COOKBOOK, target="existence_command")
    runner.return_value = mock.MagicMock(
        stdout="yoink", stderr="unexpected", returncode=0
    )
    check = make_command._check_command(
        {"command": "sub", "stdout": "yoink", "stderr": "expected"}
    )
    assert check is False


@mock.patch("yamk.command.make.subprocess.run")
def test_check_command_with_expected_output(runner: mock.MagicMock) -> None:
    make_command = get_make_command(cookbook_name=COOKBOOK, target="existence_command")
    runner.return_value = mock.MagicMock(
        stdout="yoink", stderr="expected", returncode=0
    )
    check = make_command._check_command(
        {"command": "sub", "stdout": "yoink", "stderr": "expected"}
    )
    assert check is True


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_make_with_assumed_up_to_date_target(runner: mock.MagicMock) -> None:
    target = "keep_ts"
    make_command = get_make_command(
        cookbook_name=COOKBOOK, target=target, up_to_date=[target]
    )
    make_command.phony_dir.mkdir(exist_ok=True)
    make_command.phony_dir.joinpath(target).unlink(missing_ok=True)
    make_command.make()
    assert runner.call_count == 0


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_make_with_update_touches_target(runner: mock.MagicMock) -> None:
    target = "update_ts"
    make_command = get_make_command(cookbook_name=COOKBOOK, target=target)
    target_path = make_command.base_dir.joinpath(target)
    target_path.unlink(missing_ok=True)
    make_command.phony_dir.mkdir(exist_ok=True)
    make_command.phony_dir.joinpath("keep_ts").touch()
    os.utime(make_command.phony_dir, times=(2, 3))
    os.utime(make_command.phony_dir.joinpath("keep_ts"), times=(1, 5))
    make_command.make()
    assert runner.call_count == 1
    calls = [mock.call("echo update_ts", **make_command.subprocess_kwargs)]
    assert runner.call_args_list == calls
    assert target_path.exists()
    target_path.unlink()


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_make_with_exists_only_target_missing(runner: mock.MagicMock) -> None:
    target = "exists_only"
    make_command = get_make_command(cookbook_name=COOKBOOK, target=target)
    make_command.base_dir.joinpath(target).unlink(missing_ok=True)
    make_command.make()
    assert runner.call_count == 1
    calls = [mock.call("ls", **make_command.subprocess_kwargs)]
    assert runner.call_args_list == calls


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_make_build_due_to_requirement(runner: mock.MagicMock) -> None:
    target = "requires_build"
    make_command = get_make_command(cookbook_name=COOKBOOK, target=target)
    make_command.phony_dir.joinpath("keep_ts").unlink(missing_ok=True)
    make_command.base_dir.joinpath(target).touch()
    make_command.make()
    assert runner.call_count == 2
    calls = [
        mock.call("ls", **make_command.subprocess_kwargs),
        mock.call("echo 42", **make_command.subprocess_kwargs),
    ]
    assert runner.call_args_list == calls


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_make_with_recursive_requirement(runner: mock.MagicMock) -> None:
    make_command = get_make_command(
        cookbook_name=COOKBOOK, target="recursive_requirement"
    )
    recursive_dir = make_command.base_dir.joinpath("dir")
    recursive_dir.mkdir(exist_ok=True)
    recursive_dir.joinpath("file_in_dir").touch()
    os.utime(recursive_dir, times=(1, 2))
    os.utime(recursive_dir.joinpath("file_in_dir"), times=(1, 4))
    make_command.make()
    assert runner.call_count == 1
    calls = [mock.call("ls", **make_command.subprocess_kwargs)]
    assert runner.call_args_list == calls


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_make_nested_requires(runner: mock.MagicMock) -> None:
    make_command = get_make_command(cookbook_name=COOKBOOK, target="nested_requires")
    make_command.make()
    assert runner.call_count == 2
    calls = [
        mock.call("echo one", **make_command.subprocess_kwargs),
        mock.call("echo two", **make_command.subprocess_kwargs),
    ]
    assert sorted(runner.call_args_list) == sorted(calls)


REQUIREMENT_EXISTS_ONLY_TOML = """\
["$globals"]
version = "8.1"

[shared_req]
requires = ["source_file"]
commands = ["echo shared"]

[exists_only_target]
exists_only = true
requires = ["source_file"]
commands = ["echo exists_only_target"]

[consumer_exists_only]
requires = [
    {target = "shared_req", exists_only = true},
]
commands = ["echo consumer_exists_only"]

[consumer_normal]
requires = ["shared_req"]
commands = ["echo consumer_normal"]

[both]
phony = true
requires = ["consumer_exists_only", "consumer_normal"]
commands = ["echo both"]

[strict_consumer]
requires = [
    {target = "exists_only_target", exists_only = false},
]
commands = ["echo strict_consumer"]

[plain_consumer]
requires = [
    {target = "plain.txt", exists_only = true},
]
commands = ["echo plain_consumer"]

[mixed_consumer]
requires = [
    "normal_dep",
    {target = "plain.txt", exists_only = true},
]
commands = ["echo mixed_consumer"]

[var_consumer]
phony = true
requires = [
    {target = "${req_var}", exists_only = true},
]
commands = ["echo '${.requirements}'"]

[var_consumer.vars]
req_var = "plain.txt"

[missing_plain_consumer]
requires = [
    {target = "missing.txt", exists_only = true},
]
commands = ["echo missing"]

[dup_normal_first]
requires = [
    "shared_req",
    {target = "shared_req", exists_only = true},
]
commands = ["echo dup_normal_first"]

[dup_exists_only_first]
requires = [
    {target = "shared_req", exists_only = true},
    "shared_req",
]
commands = ["echo dup_exists_only_first"]

[escaped_req_consumer]
phony = true
requires = [
    "a_$${x}",
    {target = "$${x}", exists_only = true},
]
commands = ["echo '${.requirements}'"]

[phony_check_no_flag]
phony = true
existence_check = {command = "check_cmd", stdout = "ok"}
commands = ["echo build_phony_check_no_flag"]

[consumer_phony_check_exists_only]
phony = true
requires = [
    {target = "phony_check_no_flag", exists_only = true},
]
commands = ["echo consumer_phony_check_exists_only"]

[phony_check_strict]
phony = true
exists_only = true
keep_ts = true
existence_check = {command = "check_cmd", stdout = "ok"}
requires = ["source_file"]
commands = ["echo build_phony_check_strict"]

[consumer_phony_check_strict]
phony = true
requires = [
    {target = "phony_check_strict", exists_only = false},
]
commands = ["echo consumer_phony_check_strict"]
"""


def _write_toml_cookbook(tmp_path: Path) -> Path:
    cookbook = tmp_path.joinpath("cookbook.toml")
    cookbook.write_text(REQUIREMENT_EXISTS_ONLY_TOML, encoding="utf-8")
    return cookbook


def _touch_with_mtime(path: Path, mtime: int) -> None:
    path.touch()
    os.utime(path, times=(mtime, mtime))


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_requirement_exists_only_skips_existing_stale_requirement(
    runner: mock.MagicMock, tmp_path: Path
) -> None:
    cookbook = _write_toml_cookbook(tmp_path)
    _touch_with_mtime(tmp_path.joinpath("consumer_exists_only"), 10)
    _touch_with_mtime(tmp_path.joinpath("shared_req"), 20)
    _touch_with_mtime(tmp_path.joinpath("source_file"), 30)

    make_command = get_make_command(cookbook=cookbook, target="consumer_exists_only")
    make_command.make()
    assert runner.call_count == 0


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_requirement_exists_only_builds_consumer_without_rebuilding_existing_req(
    runner: mock.MagicMock, tmp_path: Path
) -> None:
    cookbook = _write_toml_cookbook(tmp_path)
    _touch_with_mtime(tmp_path.joinpath("shared_req"), 20)
    _touch_with_mtime(tmp_path.joinpath("source_file"), 30)

    make_command = get_make_command(cookbook=cookbook, target="consumer_exists_only")
    make_command.make()
    assert runner.call_args_list == [
        mock.call("echo consumer_exists_only", **make_command.subprocess_kwargs)
    ]


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_requirement_exists_only_builds_missing_requirement(
    runner: mock.MagicMock, tmp_path: Path
) -> None:
    cookbook = _write_toml_cookbook(tmp_path)
    _touch_with_mtime(tmp_path.joinpath("source_file"), 30)

    make_command = get_make_command(cookbook=cookbook, target="consumer_exists_only")
    make_command.make()
    assert runner.call_args_list == [
        mock.call("echo shared", **make_command.subprocess_kwargs),
        mock.call("echo consumer_exists_only", **make_command.subprocess_kwargs),
    ]


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_requirement_exists_only_does_not_mutate_shared_target_in_same_dag(
    runner: mock.MagicMock, tmp_path: Path
) -> None:
    cookbook = _write_toml_cookbook(tmp_path)
    _touch_with_mtime(tmp_path.joinpath("consumer_exists_only"), 10)
    _touch_with_mtime(tmp_path.joinpath("consumer_normal"), 10)
    _touch_with_mtime(tmp_path.joinpath("shared_req"), 20)
    _touch_with_mtime(tmp_path.joinpath("source_file"), 30)

    make_command = get_make_command(cookbook=cookbook, target="both")
    make_command.make()
    assert runner.call_args_list == [
        mock.call("echo shared", **make_command.subprocess_kwargs),
        mock.call("echo consumer_normal", **make_command.subprocess_kwargs),
        mock.call("echo both", **make_command.subprocess_kwargs),
    ]


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_requirement_exists_only_false_overrides_target_exists_only(
    runner: mock.MagicMock, tmp_path: Path
) -> None:
    cookbook = _write_toml_cookbook(tmp_path)
    _touch_with_mtime(tmp_path.joinpath("strict_consumer"), 10)
    _touch_with_mtime(tmp_path.joinpath("exists_only_target"), 20)
    _touch_with_mtime(tmp_path.joinpath("source_file"), 30)

    make_command = get_make_command(cookbook=cookbook, target="strict_consumer")
    make_command.make()
    assert runner.call_args_list == [
        mock.call("echo exists_only_target", **make_command.subprocess_kwargs),
        mock.call("echo strict_consumer", **make_command.subprocess_kwargs),
    ]


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_requirement_exists_only_with_plain_file_ignores_newer_mtime(
    runner: mock.MagicMock, tmp_path: Path
) -> None:
    cookbook = _write_toml_cookbook(tmp_path)
    _touch_with_mtime(tmp_path.joinpath("plain_consumer"), 10)
    _touch_with_mtime(tmp_path.joinpath("plain.txt"), 20)

    make_command = get_make_command(cookbook=cookbook, target="plain_consumer")
    make_command.make()
    assert runner.call_count == 0


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
@pytest.mark.parametrize(
    ("normal_dep_mtime", "expected_calls"),
    [
        (5, 0),
        (15, 1),
    ],
)
def test_requirement_exists_only_mixed_with_normal_requirement(
    runner: mock.MagicMock,
    tmp_path: Path,
    normal_dep_mtime: int,
    expected_calls: int,
) -> None:
    cookbook = _write_toml_cookbook(tmp_path)
    _touch_with_mtime(tmp_path.joinpath("mixed_consumer"), 10)
    _touch_with_mtime(tmp_path.joinpath("normal_dep"), normal_dep_mtime)
    _touch_with_mtime(tmp_path.joinpath("plain.txt"), 20)

    make_command = get_make_command(cookbook=cookbook, target="mixed_consumer")
    make_command.make()
    assert runner.call_count == expected_calls


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_requirement_exists_only_implicit_requirements_var(
    runner: mock.MagicMock, tmp_path: Path
) -> None:
    cookbook = _write_toml_cookbook(tmp_path)
    _touch_with_mtime(tmp_path.joinpath("plain.txt"), 10)

    make_command = get_make_command(cookbook=cookbook, target="var_consumer")
    make_command.make()
    assert runner.call_args_list == [
        mock.call("echo 'plain.txt'", **make_command.subprocess_kwargs)
    ]


def test_requirement_exists_only_missing_plain_file_raises(tmp_path: Path) -> None:
    cookbook = _write_toml_cookbook(tmp_path)
    make_command = get_make_command(cookbook=cookbook, target="missing_plain_consumer")
    with pytest.raises(ValueError, match=r"No recipe to build .*missing\.txt"):
        make_command.make()


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_duplicate_requirement_first_entry_wins_normal_first(
    runner: mock.MagicMock, tmp_path: Path
) -> None:
    cookbook = _write_toml_cookbook(tmp_path)
    _touch_with_mtime(tmp_path.joinpath("dup_normal_first"), 10)
    _touch_with_mtime(tmp_path.joinpath("shared_req"), 20)
    _touch_with_mtime(tmp_path.joinpath("source_file"), 30)

    make_command = get_make_command(cookbook=cookbook, target="dup_normal_first")
    with pytest.warns(RuntimeWarning, match="only the first will be considered"):
        make_command.make()
    assert runner.call_args_list == [
        mock.call("echo shared", **make_command.subprocess_kwargs),
        mock.call("echo dup_normal_first", **make_command.subprocess_kwargs),
    ]


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_duplicate_requirement_first_entry_wins_exists_only_first(
    runner: mock.MagicMock, tmp_path: Path
) -> None:
    cookbook = _write_toml_cookbook(tmp_path)
    _touch_with_mtime(tmp_path.joinpath("dup_exists_only_first"), 10)
    _touch_with_mtime(tmp_path.joinpath("shared_req"), 20)
    _touch_with_mtime(tmp_path.joinpath("source_file"), 30)

    make_command = get_make_command(cookbook=cookbook, target="dup_exists_only_first")
    with pytest.warns(RuntimeWarning, match="only the first will be considered"):
        make_command.make()
    assert runner.call_count == 0


@mock.patch("yamk.command.make.subprocess.run", new_callable=runner_exit_success)
def test_escaped_var_in_requirements_is_not_double_expanded(
    runner: mock.MagicMock, tmp_path: Path
) -> None:
    cookbook = _write_toml_cookbook(tmp_path)
    _touch_with_mtime(tmp_path.joinpath("a_${x}"), 10)
    _touch_with_mtime(tmp_path.joinpath("${x}"), 10)

    make_command = get_make_command(cookbook=cookbook, target="escaped_req_consumer")
    make_command.make()
    assert runner.call_args_list == [
        mock.call("echo 'a_${x} ${x}'", **make_command.subprocess_kwargs)
    ]


@mock.patch("yamk.command.make.subprocess.run")
def test_phony_existence_check_with_edge_exists_only_true(
    runner: mock.MagicMock, tmp_path: Path
) -> None:
    cookbook = _write_toml_cookbook(tmp_path)
    runner.return_value = mock.MagicMock(stdout="ok", stderr="", returncode=0)

    make_command = get_make_command(
        cookbook=cookbook, target="consumer_phony_check_exists_only"
    )
    make_command.make()
    assert runner.call_args_list == [
        mock.call(
            "check_cmd",
            capture_output=True,
            text=True,
            **make_command.subprocess_kwargs,
        ),
        mock.call(
            "echo consumer_phony_check_exists_only", **make_command.subprocess_kwargs
        ),
    ]


@mock.patch("yamk.command.make.subprocess.run")
def test_phony_existence_check_with_edge_exists_only_false_rebuilds_when_stale(
    runner: mock.MagicMock, tmp_path: Path
) -> None:
    cookbook = _write_toml_cookbook(tmp_path)
    runner.return_value = mock.MagicMock(stdout="ok", stderr="", returncode=0)
    _touch_with_mtime(tmp_path.joinpath("source_file"), 30)

    make_command = get_make_command(
        cookbook=cookbook, target="consumer_phony_check_strict"
    )
    make_command.phony_dir.mkdir(exist_ok=True)
    _touch_with_mtime(make_command.phony_dir.joinpath("phony_check_strict"), 20)

    make_command.make()
    assert runner.call_args_list == [
        mock.call(
            "check_cmd",
            capture_output=True,
            text=True,
            **make_command.subprocess_kwargs,
        ),
        mock.call("echo build_phony_check_strict", **make_command.subprocess_kwargs),
        mock.call("echo consumer_phony_check_strict", **make_command.subprocess_kwargs),
    ]


@mock.patch("yamk.command.make.subprocess.run")
def test_phony_existence_check_with_edge_exists_only_false_skips_when_fresh(
    runner: mock.MagicMock, tmp_path: Path
) -> None:
    cookbook = _write_toml_cookbook(tmp_path)
    runner.return_value = mock.MagicMock(stdout="ok", stderr="", returncode=0)
    _touch_with_mtime(tmp_path.joinpath("source_file"), 10)

    make_command = get_make_command(
        cookbook=cookbook, target="consumer_phony_check_strict"
    )
    make_command.phony_dir.mkdir(exist_ok=True)
    _touch_with_mtime(make_command.phony_dir.joinpath("phony_check_strict"), 20)

    make_command.make()
    assert runner.call_args_list == [
        mock.call(
            "check_cmd",
            capture_output=True,
            text=True,
            **make_command.subprocess_kwargs,
        ),
        mock.call("echo consumer_phony_check_strict", **make_command.subprocess_kwargs),
    ]


@mock.patch("yamk.command.make.subprocess.run")
def test_phony_existence_check_with_edge_exists_only_false_rebuilds_without_ts(
    runner: mock.MagicMock, tmp_path: Path
) -> None:
    cookbook = _write_toml_cookbook(tmp_path)
    runner.return_value = mock.MagicMock(stdout="ok", stderr="", returncode=0)
    _touch_with_mtime(tmp_path.joinpath("source_file"), 10)

    make_command = get_make_command(
        cookbook=cookbook, target="consumer_phony_check_strict"
    )
    make_command.make()
    assert runner.call_args_list == [
        mock.call("echo build_phony_check_strict", **make_command.subprocess_kwargs),
        mock.call("echo consumer_phony_check_strict", **make_command.subprocess_kwargs),
    ]
