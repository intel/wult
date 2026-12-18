# vim: ts=4 sw=4 tw=100 et ai si
#
# Copyright (C) 2026 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause
#
# Author: Artem Bityutskiy <artem.bityutskiy@linux.intel.com>

"""Test that the wult and pbe raw data providers access the driver debugfs files with 'su'."""

# pylint: disable=protected-access

from __future__ import annotations

import typing
from pathlib import Path

from wultlibs import _PbeRawDataProvider, _WultRawDataProvider

if typing.TYPE_CHECKING:
    from typing import Self

class _FakeFObj:
    """A fake file object that reads "1000" and discards the written data."""

    def __enter__(self) -> Self:
        """
        Enter the runtime context.

        Returns:
            The file object.
        """

        return self

    def __exit__(self, *_: object):
        """Exit the runtime context."""

    def read(self) -> str:
        """
        Read the file.

        Returns:
            The "1000" string.
        """

        return "1000"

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
    """A fake process manager that records the 'su' argument values of 'open()'."""

    def __init__(self):
        """Initialize a class instance."""

        self.hostmsg = ""
        self.sus: list[bool] = []

    def open(self, _: Path, __: str, su: bool = False) -> _FakeFObj:
        """
        Record 'su'.

        Args:
            su: The 'su' argument value to record.

        Returns:
            A fake file object.
        """

        self.sus.append(su)
        return _FakeFObj()

def test_wult_provider_su():
    """Test that 'WultRawDataProvider' accesses the driver files with superuser privileges."""

    pman = _FakeProcessManager()
    cls = _WultRawDataProvider.WultRawDataProvider
    prov = cls.__new__(cls)
    prov._pman = pman
    prov._basedir = Path("/sys/kernel/debug/wult")
    prov._enabled_path = prov._basedir / "enabled"
    prov.ldist = (1000, 2000)

    prov.start()
    prov.stop()
    prov._set_launch_distance()
    assert prov._get_ldist_limits() == (1000, 1000)
    assert pman.sus == [True] * 6

def test_pbe_provider_su():
    """Test that 'PbeRawDataProvider' accesses the driver files with superuser privileges."""

    pman = _FakeProcessManager()
    cls = _PbeRawDataProvider.PbeRawDataProvider
    prov = cls.__new__(cls)
    prov._pman = pman
    prov._basedir = Path("/sys/kernel/debug/pbe")
    prov._enable_path = prov._basedir / "enabled"

    prov.set_ldist(1000)
    prov.start()
    prov.stop()
    assert pman.sus == [True] * 3
