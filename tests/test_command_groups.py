from subprocess import CompletedProcess

from volatility_gui.command_groups import (
    GroupingStrategy,
    VolatilityCommand,
    execute_group,
    group_commands_by_name,
)


def test_groups_commands_by_name_prefix():
    commands = [
        VolatilityCommand.from_sequence("windows.pslist.PsList", ["vol", "pslist"]),
        VolatilityCommand.from_sequence("windows.netscan.NetScan", ["vol", "netscan"]),
        VolatilityCommand.from_sequence("linux.pslist.PsList", ["vol", "linux-pslist"]),
    ]

    groups = group_commands_by_name(commands)

    assert list(groups) == ["windows", "linux"]
    assert [command.name for command in groups["windows"].commands] == [
        "windows.pslist.PsList",
        "windows.netscan.NetScan",
    ]


def test_groups_commands_by_category_with_fallback():
    commands = [
        VolatilityCommand.from_sequence("pslist", ["vol", "pslist"], category="processes"),
        VolatilityCommand.from_sequence("filescan", ["vol", "filescan"]),
    ]

    groups = group_commands_by_name(commands, strategy=GroupingStrategy.CATEGORY)

    assert list(groups) == ["processes", "uncategorized"]


def test_execute_group_runs_every_command_automatically():
    commands = [
        VolatilityCommand.from_sequence("windows.pslist.PsList", ["echo", "pslist"]),
        VolatilityCommand.from_sequence("windows.netscan.NetScan", ["echo", "netscan"]),
    ]
    group = group_commands_by_name(commands)["windows"]
    seen = []

    def fake_runner(argv):
        seen.append(tuple(argv))
        return CompletedProcess(argv, 0, stdout="done\n", stderr="")

    report = execute_group(group, runner=fake_runner)

    assert report.ok is True
    assert seen == [("echo", "pslist"), ("echo", "netscan")]
    assert [result.command.name for result in report.results] == [
        "windows.pslist.PsList",
        "windows.netscan.NetScan",
    ]


def test_execute_group_can_stop_after_failure():
    commands = [
        VolatilityCommand.from_sequence("windows.pslist.PsList", ["vol", "pslist"]),
        VolatilityCommand.from_sequence("windows.netscan.NetScan", ["vol", "netscan"]),
    ]
    group = group_commands_by_name(commands)["windows"]

    def fake_runner(argv):
        return CompletedProcess(argv, 1, stdout="", stderr="boom")

    report = execute_group(group, runner=fake_runner, stop_on_failure=True)

    assert report.ok is False
    assert len(report.results) == 1
