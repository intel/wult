# vim: ts=4 sw=4 tw=100 et ai si
#
# Copyright (C) 2026 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause
#
# Author: Artem Bityutskiy <artem.bityutskiy@linux.intel.com>

"""Test that the raw data providers use superuser privileges for the driver files and helpers."""

# pylint: disable=protected-access

from __future__ import annotations

import typing
from pathlib import Path

import pytest

from wultlibs import _PbeRawDataProvider, _RawDataProvider, _WultRawDataProvider

if typing.TYPE_CHECKING:
    from typing import Any, Self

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

class _FakeHelperProcess:
    """A fake helper process that does not exit."""

    pid = 1234

    def write_stdin(self, _: bytes):
        """Discard the data written to standard input."""

    def wait(self, **_: Any) -> tuple[str, str, None]:
        """
        Pretend that the process did not exit.

        Returns:
            Empty standard output and standard error, and no exit code.
        """

        return "", "", None

    def close(self):
        """Close the fake process."""

class _FakeHelperProcessManager:
    """A fake process manager that records the 'su' argument values of the run methods."""

    def __init__(self):
        """Initialize a class instance."""

        self.hostmsg = ""
        self.calls: list[tuple[str, bool]] = []

    def run_async(self, _: str, su: bool = False) -> _FakeHelperProcess:
        """
        Record 'su'.

        Args:
            su: The 'su' argument value to record.

        Returns:
            A fake helper process.
        """

        self.calls.append(("run_async", su))
        return _FakeHelperProcess()

    def run_verify(self, _: str, su: bool = False) -> tuple[str, str]:
        """
        Record 'su'.

        Args:
            su: The 'su' argument value to record.

        Returns:
            The max. launch distance line of the helper and empty standard error.
        """

        self.calls.append(("run_verify", su))
        return "ndl-helper: max. ldist: 5000\n", ""

def test_helper_su(monkeypatch: pytest.MonkeyPatch):
    """Test that 'HelperRawDataProviderBase' runs and stops the helper with superuser privileges."""

    pman = _FakeHelperProcessManager()

    def _signal_processes(*_: Any, su: bool = False, **__: Any) -> list[Any]:
        """
        Record 'su'.

        Args:
            su: The 'su' argument value to record.

        Returns:
            An empty list.
        """

        pman.calls.append(("signal_processes", su))
        return []

    def _signal_pids(*_: Any, su: bool = False, **__: Any):
        """
        Record 'su'.

        Args:
            su: The 'su' argument value to record.
        """

        pman.calls.append(("signal_pids", su))

    monkeypatch.setattr(_RawDataProvider.ProcHelpers, "signal_processes", _signal_processes)
    monkeypatch.setattr(_RawDataProvider.ProcHelpers, "signal_pids", _signal_pids)

    cls = _RawDataProvider.HelperRawDataProviderBase
    prov = cls.__new__(cls)
    prov._pman = pman
    prov._helper_path = Path("/usr/bin/ndl-helper")
    prov._helper_opts = None
    prov._helpername = "ndl-helper"

    assert prov._get_ldist_limits() == (1000, 5000)
    prov.prepare()
    prov._start_helper()
    prov._exit_helper()

    expected = [("run_verify", True), ("signal_processes", True), ("run_async", True),
                ("signal_pids", True)]
    assert pman.calls == expected
