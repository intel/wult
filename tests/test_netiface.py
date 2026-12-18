# vim: ts=4 sw=4 tw=100 et ai si
#
# Copyright (C) 2026 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause
#
# Author: Artem Bityutskiy <artem.bityutskiy@linux.intel.com>

"""Tests for the 'NetIface' module."""

# pylint: disable=protected-access

from __future__ import annotations

import typing

from wultlibs import NetIface

if typing.TYPE_CHECKING:
    from pathlib import Path
    from typing import Self

class _FakeFObj:
    """A fake file object that discards the written data."""

    def __enter__(self) -> Self:
        """
        Enter the runtime context.

        Returns:
            The file object.
        """

        return self

    def __exit__(self, *_: object):
        """Exit the runtime context."""

    def write(self, data: str) -> int:
        """
        Discard 'data'.

        Args:
            data: The data to discard.

        Returns:
            The length of 'data'.
        """

        return len(data)

class _FakeProcessManager:
    """A fake process manager that records the commands and the 'su' argument values."""

    def __init__(self):
        """Initialize a class instance."""

        self.hostmsg = ""
        self.calls: list[tuple[str, bool]] = []

    def run_verify(self, cmd: str, su: bool = False) -> tuple[str, str]:
        """
        Record 'cmd' and 'su' instead of running 'cmd'.

        Args:
            cmd: The command to record.
            su: The 'su' argument value to record.

        Returns:
            Empty standard output and standard error.
        """

        self.calls.append((cmd, su))
        return "", ""

    def is_file(self, _: Path) -> bool:
        """
        Pretend that the file exists.

        Returns:
            'True'.
        """

        return True

    def open(self, path: Path, _: str, su: bool = False) -> _FakeFObj:
        """
        Record 'path' and 'su'.

        Args:
            path: The path to record.
            su: The 'su' argument value to record.

        Returns:
            A fake file object.
        """

        self.calls.append((f"open {path}", su))
        return _FakeFObj()

def test_su():
    """Test that 'NetIface' configures the network interface with superuser privileges."""

    pman = _FakeProcessManager()
    netif = NetIface.NetIface.__new__(NetIface.NetIface)
    netif._pman = pman
    netif.ifname = "eth0"

    netif.up()
    netif.down()
    netif.disable_ipv6()
    netif.set_ipv4_addr("10.0.0.2/24")
    netif._saved_ip_info = {"ipv4": {"ip_cidr": "10.0.0.1/24"}}
    netif.restore_ipv4_addr()

    privileged = [(cmd, su) for cmd, su in pman.calls if cmd != "ip address show eth0"]
    assert len(privileged) == 5
    assert all(su for _, su in privileged)
    assert ("open /proc/sys/net/ipv6/conf/eth0/disable_ipv6", True) in privileged
