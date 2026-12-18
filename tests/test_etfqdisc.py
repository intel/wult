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

from wultlibs import _ETFQdisc

if typing.TYPE_CHECKING:
    from typing import Any

class _FakeTCProcessManager:
    """A fake process manager that records the commands instead of running 'tc'."""

    def __init__(self):
        """Initialize a class instance."""

        self.cmds: list[tuple[str, dict[str, str] | None]] = []

    def run(self, cmd: str, env: dict[str, str] | None = None, **_: Any) -> tuple[str, str, int]:
        """
        Record 'cmd' and 'env' instead of running 'cmd'.

        Args:
            cmd: The command to record.
            env: The 'env' argument value to record.

        Returns:
            Empty standard output and standard error, and exit code 0.
        """

        self.cmds.append((cmd, env))
        return "", "", 0

def test_run_tc_cmd_locale():
    """Test that '_run_tc_cmd()' runs 'tc' in the C locale."""

    pman = _FakeTCProcessManager()
    etfqdisc = _ETFQdisc.ETFQdisc.__new__(_ETFQdisc.ETFQdisc)
    etfqdisc._pman = pman

    cmd = "tc qdisc replace dev eth0 parent 100:1 etf clockid CLOCK_TAI delta 200000"
    etfqdisc._run_tc_cmd(cmd)
    assert pman.cmds == [(cmd, {"LC_ALL": "C"})]
