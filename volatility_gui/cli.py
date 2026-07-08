"""Small CLI for previewing and executing named command groups."""

from __future__ import annotations

import argparse
import json
import sys

from volatility_gui.command_groups import (
    GroupingStrategy,
    VolatilityCommand,
    execute_group,
    group_commands_by_name,
)


def _load_commands(path: str) -> list[VolatilityCommand]:
    with open(path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)

    commands = []
    for item in payload.get("commands", []):
        commands.append(
            VolatilityCommand.from_sequence(
                item["name"],
                item["argv"],
                category=item.get("category"),
            )
        )
    return commands


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run all commands in a named group.")
    parser.add_argument("commands_json", help="JSON file containing command definitions")
    parser.add_argument("group", help="Group name to execute")
    parser.add_argument(
        "--strategy",
        choices=[strategy.value for strategy in GroupingStrategy],
        default=GroupingStrategy.PREFIX.value,
        help="How command names are grouped",
    )
    parser.add_argument(
        "--stop-on-failure",
        action="store_true",
        help="Stop executing remaining commands after the first failed command",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    groups = group_commands_by_name(
        _load_commands(args.commands_json),
        strategy=GroupingStrategy(args.strategy),
    )

    group = groups.get(args.group)
    if group is None:
        available = ", ".join(sorted(groups)) or "none"
        print(f"Unknown group '{args.group}'. Available groups: {available}", file=sys.stderr)
        return 2

    report = execute_group(group, stop_on_failure=args.stop_on_failure)
    for result in report.results:
        status = "ok" if result.ok else f"failed({result.returncode})"
        print(f"[{status}] {result.command.name}")
        if result.stdout:
            print(result.stdout, end="")
        if result.stderr:
            print(result.stderr, end="", file=sys.stderr)

    return 0 if report.ok else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
