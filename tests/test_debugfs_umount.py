# vim: ts=4 sw=4 tw=100 et ai si
#
# Copyright (C) 2026 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause
#
# Author: Artem Bityutskiy <artem.bityutskiy@linux.intel.com>

"""Test that the '_FTrace' and '_RawDataProvider' modules unmount the debugfs they mounted."""

# pylint: disable=protected-access

from __future__ import annotations

import typing
from pathlib import Path

import pytest
from pepclibs.helperlibs.Exceptions import Error

from wultlibs import _FTrace, _RawDataProvider

if typing.TYPE_CHECKING:
    from typing import Any, NoReturn

# The debugfs mount point used in the tests.
_MNTPOINT: typing.Final = Path("/tmp/wult test/debugfs")

class _FakeProcessManager:
    """A fake process manager that records the commands instead of running them."""

    def __init__(self):
        """Initialize a class instance."""

        self.cmds: list[tuple[str, str]] = []

    def run(self, cmd: str, **_: Any) -> tuple[str, str, int]:
        """
        Record 'cmd' instead of running it.

        Args:
            cmd: The command to record.

        Returns:
            Empty standard output and standard error, and exit code 0.
        """

        self.cmds.append(("run", cmd))
        return "", "", 0

    def run_verify(self, cmd: str, **_: Any) -> tuple[str, str]:
        """
        Record 'cmd' instead of running it.

        Args:
            cmd: The command to record.

        Returns:
            Empty standard output and standard error.
        """

        self.cmds.append(("run_verify", cmd))
        return "", ""

def test_ftrace_umount():
    """Test that 'FTrace.close()' unmounts the debugfs it mounted."""

    pman = _FakeProcessManager()
    ftrace = _FTrace.FTrace.__new__(_FTrace.FTrace)
    ftrace._pman = pman
    ftrace._reader = None
    ftrace._disable_tracing = False
    ftrace._debugfs_mntpoint = _MNTPOINT
    ftrace._unmount_debugfs = True

    ftrace.close()
    assert pman.cmds == [("run_verify", "umount '/tmp/wult test/debugfs'")]

def test_raw_data_provider_umount():
    """Test that 'DrvRawDataProviderBase.close()' unmounts the debugfs it mounted."""

    pman = _FakeProcessManager()
    cls = _RawDataProvider.DrvRawDataProviderBase
    provider = cls.__new__(cls)
    provider.dev = None
    provider._pman = pman
    provider.drvobjs = []
    provider.debugfs_mntpoint = _MNTPOINT
    provider._unmount_debugfs = True

    provider.close()
    assert pman.cmds == [("run_verify", "umount '/tmp/wult test/debugfs'")]

class _FailingProcessManager(_FakeProcessManager):
    """A fake process manager that fails all commands it records."""

    def run_verify(self, cmd: str, **kwargs: Any) -> NoReturn:
        """
        Record 'cmd' and fail.

        Args:
            cmd: The command to record.
            **kwargs: The 'run_verify()' arguments.

        Raises:
            Error: Always, as if 'cmd' failed.
        """

        super().run_verify(cmd, **kwargs)
        raise Error(f"Command '{cmd}' failed")

def test_raw_data_provider_umount_failure(monkeypatch: pytest.MonkeyPatch):
    """Test that 'DrvRawDataProviderBase.close()' warns about a failed debugfs unmount."""

    warnings: list[str] = []
    monkeypatch.setattr(_RawDataProvider._LOG, "warning", lambda msg: warnings.append(str(msg)))

    pman = _FailingProcessManager()
    cls = _RawDataProvider.DrvRawDataProviderBase
    provider = cls.__new__(cls)
    provider.dev = None
    provider._pman = pman
    provider.drvobjs = []
    provider.debugfs_mntpoint = _MNTPOINT
    provider._unmount_debugfs = True

    provider.close()
    assert pman.cmds == [("run_verify", "umount '/tmp/wult test/debugfs'")]
    assert warnings == ["Command 'umount '/tmp/wult test/debugfs'' failed"]
