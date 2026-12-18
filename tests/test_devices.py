# vim: ts=4 sw=4 tw=100 et ai si
#
# Copyright (C) 2026 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause
#
# Author: Artem Bityutskiy <artem.bityutskiy@linux.intel.com>

"""Tests for the 'Devices' module."""

# pylint: disable=protected-access

from __future__ import annotations

import typing
from pathlib import Path

import pytest

from wultlibs import Devices

if typing.TYPE_CHECKING:
    from typing import Self

    from pepclibs.helperlibs.PCI import PCIInfoTypedDict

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
    """A fake process manager that records the opened paths and the 'su' argument values."""

    def __init__(self):
        """Initialize a class instance."""

        self.hostmsg = ""
        self.opens: list[tuple[str, bool]] = []

    def exists(self, _: Path) -> bool:
        """
        Pretend that the path exists.

        Returns:
            'True'.
        """

        return True

    def open(self, path: Path | str, _: str, su: bool = False) -> _FakeFObj:
        """
        Record 'path' and 'su'.

        Args:
            path: The path to record.
            su: The 'su' argument value to record.

        Returns:
            A fake file object.
        """

        self.opens.append((Path(path).name, su))
        return _FakeFObj()

def test_bind_unbind_su(monkeypatch: pytest.MonkeyPatch):
    """Test that the PCI device 'bind()' and 'unbind()' write sysfs with superuser privileges."""

    pman = _FakeProcessManager()
    pci_info: PCIInfoTypedDict = {"addr": "0000:01:00.0", "vendorid": 0x8086, "devid": 0x1533}
    dev = Devices._PCIDevice.__new__(Devices._PCIDevice)
    dev._pman = pman
    dev.info = {"devid": None, "descr": None, "resolution": None}
    dev._pci_info = pci_info
    dev._orig_drvname = None
    monkeypatch.setattr(dev, "get_new_dmesg", lambda: "")

    drvpath = Path("/sys/bus/pci/drivers/wult_igb")
    drivers = [(None, None), ("wult_igb", drvpath), ("wult_igb", drvpath), (None, None)]
    monkeypatch.setattr(dev, "_get_driver", lambda: drivers.pop(0))

    dev.bind(drvname="wult_igb")
    assert dev.unbind() == "wult_igb"
    assert pman.opens == [("new_id", True), ("unbind", True)]
