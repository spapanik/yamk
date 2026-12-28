from __future__ import annotations

import itertools
import pathlib
import re
import subprocess
import sys
from time import sleep
from typing import TYPE_CHECKING, Literal, cast

from dj_settings import ConfigParser
from pyutilkit.term import SGRCodes, SGROutput, SGRString
from pyutilkit.timing import Stopwatch

from yamk.__version__ import __version__
from yamk.lib.utils import (
    DAG,
    CommandReport,
    Node,
    Recipe,
    Requirement,
    Version,
    extract_options,
    human_readable_timestamp,
    print_reports,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from yamk.lib.type_defs import ExistenceCheck, RawRecipe, SubprocessKwargs


class MakeCommand:
    def __init__(
        self,
        target: str,
        *,
        bare: bool,
        cookbook: pathlib.Path,
        cookbook_type: Literal["json", "yaml", "toml"] | None,
        dry_run: bool,
        echo_override: bool,
        extra: list[str],
        force_make: bool,
        print_timing_report: bool,
        retries: int,
        shell: str | None,
        up_to_date: list[str],
        variables: dict[str, str],
        verbosity: int,
    ) -> None:
        self.verbosity = verbosity
        self.regex_recipes: dict[re.Pattern[str], Recipe] = {}
        self.static_recipes: dict[str, Recipe] = {}
        self.aliases: dict[str, str] = {}
        self.target = target
        self.bare = bare
        self.force_make = force_make
        self.extra = extra
        self.retries = retries
        self.dry_run = dry_run
        self.echo_override = echo_override
        self.base_dir = cookbook.parent
        self.phony_dir = self.base_dir.joinpath(".yamk")
        self.arg_vars = variables
        parsed_cookbook = ConfigParser(cookbook, force_type=cookbook_type).data
        self.globals = parsed_cookbook.pop("$globals", {})
        self.version = self._get_version()
        if self.version > Version.from_string(__version__):
            msg = f"This cookbook requires an yamk >= v{self.version}"
            raise RuntimeError(msg)
        self.up_to_date = up_to_date
        self._parse_recipes(parsed_cookbook)
        self.subprocess_kwargs: SubprocessKwargs = {
            "shell": True,
            "cwd": self.base_dir,
            "executable": self.globals.get("shell") or shell,
        }
        self.print_timing_report = print_timing_report
        self.reports: list[CommandReport] = []

    def make(self) -> None:
        dag = self._preprocess_target()
        for node in filter(lambda x: x.should_build, dag):
            self._make_target(node)
        if self.print_timing_report:
            print_reports(self.reports)

    def _run_command(self, command: str) -> int:
        status = 0
        if self.dry_run:
            return status

        a, b = 1, 1
        stopwatch = Stopwatch()
        i = 0
        for i in range(self.retries + 1):
            with stopwatch:
                result = subprocess.run(  # noqa: PLW1510, S603
                    command, **self.subprocess_kwargs
                )
            status = result.returncode
            if status == 0:
                break

            if i != self.retries:
                a, b = b, a + b
                SGRString(f"{command} failed. Retrying in {a}s...").print()
                sleep(a)

        report = CommandReport(
            command=command, timing=stopwatch.elapsed, retries=i, success=(status == 0)
        )
        self.reports.append(report)
        return status

    def _check_command(self, check: ExistenceCheck) -> bool:
        if self.dry_run:
            return True

        command = check["command"]
        result = subprocess.run(  # noqa: PLW1510, S603
            command, capture_output=True, text=True, **self.subprocess_kwargs
        )
        expected_stdout = check.get("stdout")
        if expected_stdout is not None and result.stdout != expected_stdout:
            return False
        expected_stderr = check.get("stderr")
        if expected_stderr is not None and result.stderr != expected_stderr:
            return False
        return result.returncode == check.get("returncode", 0)

    def _parse_recipes(self, parsed_cookbook: dict[str, RawRecipe]) -> None:
        for target, raw_recipe in parsed_cookbook.items():
            recipe = Recipe(
                target,
                raw_recipe,
                self.base_dir,
                self.globals.get("vars", {}),
                self.arg_vars,
                extra=[],
            )

            if recipe.alias:
                self.aliases[cast("str", recipe.target)] = recipe.alias
            elif recipe.regex:
                self.regex_recipes[cast("re.Pattern[str]", recipe.target)] = recipe
            else:
                self.static_recipes[cast("str", recipe.target)] = recipe

    def _preprocess_target(self) -> DAG:
        recipe = self._extract_recipe(self.target, use_extra=True)
        if recipe is None:
            msg = f"No recipe to build {self.target}"
            raise ValueError(msg)

        root = Node(recipe)
        unprocessed = {root.target: root}
        dag = DAG(root)
        while unprocessed and not self.bare:
            _, target_node = unprocessed.popitem()
            dag.add_node(target_node)
            target_recipe = cast("Recipe", target_node.recipe)
            for index, raw_requirement in enumerate(target_recipe.requires):
                recipe = self._extract_recipe(raw_requirement.target)
                if recipe is None:
                    requirement_path = self._file_path(raw_requirement.target)
                    requirement = requirement_path.as_posix()
                    if not requirement_path.exists():
                        msg = f"No recipe to build {requirement}"
                        raise ValueError(msg)
                else:
                    requirement = cast("str", recipe.target)
                target_recipe.requires[index] = Requirement(
                    target=requirement, exists_only=raw_requirement.exists_only
                )

                if requirement in dag:
                    node = dag[requirement]
                elif requirement in unprocessed:
                    node = unprocessed[requirement]
                elif recipe is None:
                    node = Node(target=requirement)
                    dag.add_node(node)
                else:
                    node = Node(recipe)
                    unprocessed[requirement] = node
                target_node.add_requirement(
                    node, exists_only=raw_requirement.exists_only
                )
            target_node.requires.reverse()

        dag.sort()
        self._mark_unchanged(dag)
        if self.verbosity > 3:  # noqa: PLR2004
            SGRString("=== all targets ===").print()
            for node in dag:
                SGROutput(
                    [
                        f"- {node.target}:",
                        f"    timestamp: {human_readable_timestamp(node.timestamp)}",
                        f"    should_build: {node.should_build}",
                        f"    requires: {node.requires}",
                        f"    required_by: {node.required_by}",
                    ]
                ).print(sep="\n")
        return dag

    def _update_ts(self, node: Node) -> None:
        path = self._path(node)
        recipe = node.recipe
        if recipe is None:
            msg = f"No recipe to build {node.target}"
            raise ValueError(msg)
        if recipe.phony and recipe.keep_ts:
            self.phony_dir.mkdir(exist_ok=True)
            path.touch()
        if not recipe.phony and recipe.update:
            pathlib.Path(cast("str", recipe.target)).touch()

    def _make_target(self, node: Node) -> None:
        recipe = node.recipe
        if recipe is None:
            msg = f"No recipe to build {node.target}"
            raise ValueError(msg)

        if self.verbosity > 1:
            SGRString(f"=== target: {recipe.target} ===").print()

        n = len(recipe.commands)
        for i, raw_command in enumerate(recipe.commands):
            command, options = extract_options(raw_command)
            should_echo = any(self._print_reasons(recipe, options))
            if should_echo:
                self._print_command(command)
            return_code = self._run_command(command)
            if should_echo:
                self._print_result(command, return_code)
            if (
                return_code
                and not recipe.allow_failures
                and "allow_failures" not in options
            ):
                if self.print_timing_report:
                    print_reports(self.reports)
                sys.exit(return_code)
            if i != n - 1:
                SGRString("").print()
        self._update_ts(node)

    def _extract_recipe(self, target: str, *, use_extra: bool = False) -> Recipe | None:
        if target in self.aliases:
            target = self.aliases[target]

        absolute_path_target = self.base_dir.joinpath(target).as_posix()
        if target in self.static_recipes:
            recipe = self.static_recipes[target]
        elif absolute_path_target in self.static_recipes:
            recipe = self.static_recipes[absolute_path_target]
        else:
            for regex, recipe in self.regex_recipes.items():  # noqa: B007
                if re.fullmatch(regex, target) or re.fullmatch(
                    regex, absolute_path_target
                ):
                    break
            else:
                return None
        extra = self.extra if use_extra else []
        return recipe.for_target(target, extra)

    def _mark_unchanged(self, dag: DAG) -> None:
        for node in dag:
            node.should_build, node.timestamp = self._should_build(node)

    def _phony_path(self, target: str) -> pathlib.Path:
        encoded_target = target.replace(".", ".46").replace("/", ".47")
        return self.phony_dir.joinpath(encoded_target)

    def _file_path(self, target: str) -> pathlib.Path:
        return self.base_dir.joinpath(target)

    def _path(self, node: Node) -> pathlib.Path:
        recipe = node.recipe
        if recipe is None or not recipe.phony:
            return self._file_path(node.target)

        return self._phony_path(node.target)

    def _path_exists(self, node: Node, *, exists_only: bool) -> bool:
        recipe = node.recipe
        path = self._path(node)
        if recipe is not None and recipe.existence_check:
            if not recipe.phony:
                msg = "Existence commands need to be phony"
                raise ValueError(msg)
            if not recipe.exists_only and not exists_only:
                msg = "Existence commands need exists_only"
                raise ValueError(msg)
            if not exists_only:
                return path.exists() and self._check_command(recipe.existence_check)
            return self._check_command(recipe.existence_check)

        return path.exists()

    @staticmethod
    def _is_exists_only(node: Node, recipe: Recipe) -> bool:
        if not node.required_by:
            return recipe.exists_only
        return all(
            recipe.exists_only
            if (edge_exists_only := parent.requirement_exists_only.get(node)) is None
            else edge_exists_only
            for parent in node.required_by
        )

    def _should_build(self, node: Node) -> tuple[bool, float]:
        recipe = node.recipe
        path = self._path(node)
        if recipe is None:
            return False, path.stat().st_mtime
        if self.force_make:
            return True, float("inf")
        if recipe.phony and recipe.target in self.up_to_date:
            return False, float("inf")
        exists_only = self._is_exists_only(node, recipe)
        if not self._path_exists(node, exists_only=exists_only):
            return True, float("inf")
        if recipe.existence_check and exists_only:
            self._update_ts(node)
            return False, float("inf")

        if not recipe.phony and recipe.recursive:
            mtime = max(
                p.stat().st_mtime for p in itertools.chain([path], path.rglob("*"))
            )
        else:
            mtime = path.stat().st_mtime

        if exists_only:
            return False, mtime

        if not node.requires:
            msg = (
                "This target already exists and has no requirements. "
                "Consider marking it with exists_only"
            )
            raise ValueError(msg)

        tracked_requires = [
            child
            for child in node.requires
            if node.requirement_exists_only.get(child) is not True
        ]
        if not tracked_requires:
            return False, mtime

        if any(child.should_build for child in tracked_requires):
            return True, mtime

        req_ts = max(child.timestamp for child in tracked_requires)
        return req_ts > mtime, mtime

    def _print_reasons(self, recipe: Recipe, options: set[str]) -> Iterator[bool]:
        yield "echo" in options
        yield recipe.echo
        yield self.verbosity > 2  # noqa: PLR2004
        yield self.echo_override

    def _print_command(self, command: str) -> None:
        SGROutput(
            ["🔧 Running ", "`", SGRString(command, params=[SGRCodes.BOLD]), "`"]
        ).print()

    def _print_result(self, command: str, return_code: int) -> None:
        if return_code:
            prefix = "❌ "
            suffix = f" failed with exit code {return_code}"
        else:
            prefix = "✅ "
            suffix = " run successfully!"
        SGROutput(
            [prefix, "`", SGRString(command, params=[SGRCodes.BOLD]), "`", suffix]
        ).print()

    def _get_version(self) -> Version:
        try:
            version_str = self.globals["version"]
        except KeyError:
            msg = "This cookbook is missing the required $globals.version"
            raise RuntimeError(msg) from None
        return Version.from_string(version_str)
