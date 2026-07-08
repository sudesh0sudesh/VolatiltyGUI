"""Command grouping and execution helpers for Volatility3 workflows.

The GUI can use these helpers to group runnable commands by a human-readable
name, then execute every command inside the selected group automatically.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import subprocess
from typing import Callable, Iterable, Mapping, Sequence


class GroupingStrategy(str, Enum):
    """Supported ways to derive a group name from a command name."""

    PREFIX = "prefix"
    CATEGORY = "category"


@dataclass(frozen=True)
class VolatilityCommand:
    """A named Volatility3 command that can be included in a group."""

    name: str
    argv: tuple[str, ...]
    category: str | None = None

    @classmethod
    def from_sequence(
        cls,
        name: str,
        argv: Sequence[str],
        *,
        category: str | None = None,
    ) -> "VolatilityCommand":
        """Create a command while normalizing argv to an immutable tuple."""
        if not name.strip():
            raise ValueError("Command name must not be empty")
        if not argv:
            raise ValueError("Command argv must contain at least one item")
        return cls(name=name.strip(), argv=tuple(argv), category=category)


@dataclass(frozen=True)
class CommandResult:
    """Execution result for a single command."""

    command: VolatilityCommand
    returncode: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.returncode == 0


@dataclass
class CommandGroup:
    """A named set of commands executed together."""

    name: str
    commands: list[VolatilityCommand] = field(default_factory=list)

    def add(self, command: VolatilityCommand) -> None:
        self.commands.append(command)


@dataclass(frozen=True)
class GroupExecutionReport:
    """Execution report for a full group run."""

    group_name: str
    results: tuple[CommandResult, ...]

    @property
    def ok(self) -> bool:
        return all(result.ok for result in self.results)


def derive_group_name(
    command: VolatilityCommand,
    strategy: GroupingStrategy = GroupingStrategy.PREFIX,
) -> str:
    """Derive a stable group name from a command name or category.

    PREFIX groups dotted plugin-style names by the first token. For example,
    ``windows.pslist.PsList`` and ``windows.netscan.NetScan`` are grouped under
    ``windows``.
    """
    if strategy == GroupingStrategy.CATEGORY:
        return command.category or "uncategorized"

    return command.name.split(".", maxsplit=1)[0] or "uncategorized"


def group_commands_by_name(
    commands: Iterable[VolatilityCommand],
    *,
    strategy: GroupingStrategy = GroupingStrategy.PREFIX,
) -> Mapping[str, CommandGroup]:
    """Group commands by derived names while preserving input order."""
    groups: dict[str, CommandGroup] = {}
    for command in commands:
        group_name = derive_group_name(command, strategy)
        groups.setdefault(group_name, CommandGroup(name=group_name)).add(command)
    return groups


Runner = Callable[[Sequence[str]], subprocess.CompletedProcess[str]]


def _default_runner(argv: Sequence[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, capture_output=True, check=False, text=True)


def execute_group(
    group: CommandGroup,
    *,
    runner: Runner = _default_runner,
    stop_on_failure: bool = False,
) -> GroupExecutionReport:
    """Execute every command in a group automatically and return all results."""
    results: list[CommandResult] = []
    for command in group.commands:
        completed = runner(command.argv)
        result = CommandResult(
            command=command,
            returncode=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
        )
        results.append(result)
        if stop_on_failure and not result.ok:
            break

    return GroupExecutionReport(group_name=group.name, results=tuple(results))
