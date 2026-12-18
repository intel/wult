# vim: ts=4 sw=4 tw=100 et ai si
#
# Copyright (C) 2026 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause
#
# Author: Artem Bityutskiy <artem.bityutskiy@linux.intel.com>

"""Tests for the '_Nmcli' module."""

from __future__ import annotations

import typing

import pytest

from wultlibs import _Nmcli

if typing.TYPE_CHECKING:
    from typing import Any

class _FakeNmcliProcessManager:
    """A fake process manager that records the commands instead of running 'nmcli'."""

    def __init__(self, state: str):
        """
        Initialize a class instance.

        Args:
            state: The network interface state for the 'nmcli' output.
        """

        self.cmds: list[tuple[str, dict[str, str] | None]] = []
        self._state = state

    def run(self, cmd: str, env: dict[str, str] | None = None, **_: Any) -> tuple[str, str, int]:
        """
        Record 'cmd' and 'env' instead of running 'cmd'.

        Args:
            cmd: The command to record.
            env: The 'env' argument value to record.

        Returns:
            The 'nmcli' output with the network interface state, empty standard error, and exit
            code 0.
        """

        self.cmds.append((cmd, env))
        return f"GENERAL.STATE:                          {self._state}\n", "", 0

@pytest.mark.parametrize(("state", "managed"), (("10 (unmanaged)", False),
                                                ("100 (connected)", True)))
def test_is_managed_locale(state: str, managed: bool):
    """
    Test that 'is_managed()' runs 'nmcli' in the C locale and parses the network interface state.

    Args:
        state: The network interface state for the 'nmcli' output.
        managed: The expected 'is_managed()' result.
    """

    pman = _FakeNmcliProcessManager(state)
    with _Nmcli.Nmcli(pman=pman) as nmcli:
        assert nmcli.is_managed("eth0") is managed

    assert pman.cmds == [("nmcli --fields GENERAL.STATE dev show 'eth0'", {"LC_ALL": "C"})]
