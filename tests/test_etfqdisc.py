# vim: ts=4 sw=4 tw=100 et ai si
#
# Copyright (C) 2026 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause
#
# Author: Artem Bityutskiy <artem.bityutskiy@linux.intel.com>

"""Tests for the '_ETFQdisc' module."""

# pylint: disable=protected-access

from __future__ import annotations

import typing
from pathlib import Path

import pytest

from wultlibs import _ETFQdisc

if typing.TYPE_CHECKING:
    from typing import Any

class _FakePhc2sysProcess:
    """A fake 'phc2sys' process that keeps running."""

    pid = 1234

    def wait(self, **_: Any) -> tuple[str, str, None]:
        """
        Pretend that the process did not exit.

        Returns:
            Empty standard output and standard error, and no exit code.
        """

        return "", "", None

    def close(self):
        """Close the fake process."""

class _FakeTCProcessManager:
    """A fake process manager that records the commands instead of running them."""

    def __init__(self):
        """Initialize a class instance."""

        self.hostmsg = ""
        self.cmds: list[tuple[str, dict[str, str] | None, bool]] = []

    def run(self, cmd: str, env: dict[str, str] | None = None, su: bool = False,
            **_: Any) -> tuple[str, str, int]:
        """
        Record 'cmd', 'env', and 'su' instead of running 'cmd'.

        Args:
            cmd: The command to record.
            env: The 'env' argument value to record.
            su: The 'su' argument value to record.

        Returns:
            Empty standard output and standard error, and exit code 0.
        """

        self.cmds.append((cmd, env, su))
        return "", "", 0

    def run_async(self, cmd: str, su: bool = False) -> _FakePhc2sysProcess:
        """
        Record 'cmd' and 'su' instead of running 'cmd'.

        Args:
            cmd: The command to record.
            su: The 'su' argument value to record.

        Returns:
            A fake 'phc2sys' process.
        """

        self.cmds.append((cmd, None, su))
        return _FakePhc2sysProcess()

def test_run_tc_cmd_locale():
    """Test that '_run_tc_cmd()' runs 'tc' in the C locale and with superuser privileges."""

    pman = _FakeTCProcessManager()
    etfqdisc = _ETFQdisc.ETFQdisc.__new__(_ETFQdisc.ETFQdisc)
    etfqdisc._pman = pman

    cmd = "tc qdisc replace dev eth0 parent 100:1 etf clockid CLOCK_TAI delta 200000"
    etfqdisc._run_tc_cmd(cmd)
    assert pman.cmds == [(cmd, {"LC_ALL": "C"}, True)]

def test_su(monkeypatch: pytest.MonkeyPatch):
    """Test that 'ETFQdisc' resets the qdisc and runs 'phc2sys' with superuser privileges."""

    pman = _FakeTCProcessManager()
    signals: list[tuple[str, bool]] = []

    def _signal_processes(*_: Any, su: bool = False, **__: Any) -> list[Any]:
        """
        Record 'su'.

        Args:
            su: The 'su' argument value to record.

        Returns:
            An empty list.
        """

        signals.append(("signal_processes", su))
        return []

    def _signal_pids(*_: Any, su: bool = False, **__: Any):
        """
        Record 'su'.

        Args:
            su: The 'su' argument value to record.
        """

        signals.append(("signal_pids", su))

    monkeypatch.setattr(_ETFQdisc.ProcHelpers, "signal_processes", _signal_processes)
    monkeypatch.setattr(_ETFQdisc.ProcHelpers, "signal_pids", _signal_pids)

    etfqdisc = _ETFQdisc.ETFQdisc.__new__(_ETFQdisc.ETFQdisc)
    etfqdisc._pman = pman
    etfqdisc._ifname = "eth0"
    etfqdisc._phc2sys_path = Path("/usr/sbin/phc2sys")

    etfqdisc.reset_root_qdisc()
    etfqdisc.start_phc2sys()
    etfqdisc.stop_phc2sys()

    assert [su for _, _, su in pman.cmds] == [True, True]
    assert signals == [("signal_processes", True), ("signal_pids", True)]
