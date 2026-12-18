# vim: ts=4 sw=4 tw=100 et ai si
#
# Copyright (C) 2026 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause
#
# Author: Artem Bityutskiy <artem.bityutskiy@linux.intel.com>

"""Test how the '_FTrace' and '_RawDataProvider' modules mount and unmount debugfs."""

# pylint: disable=protected-access

from __future__ import annotations

import typing
from pathlib import Path
from types import SimpleNamespace

import pytest
from pepclibs.helperlibs.Exceptions import Error, ErrorNotSupported

from wultlibs import _FTrace, _RawDataProvider

if typing.TYPE_CHECKING:
    from types import ModuleType
    from typing import Any, NoReturn

# The debugfs mount point used in the tests.
_MNTPOINT: typing.Final = Path("/tmp/wult test/debugfs")

# The expected debugfs unmount command record.
_UMOUNT_CMD: typing.Final = ("run_verify", "umount '/tmp/wult test/debugfs'", True)

class _FakeProcessManager:
    """A fake process manager that records the commands instead of running them."""

    def __init__(self):
        """Initialize a class instance."""

        self.hostmsg = ""
        self.cmds: list[tuple[str, str, bool]] = []

    def run(self, cmd: str, su: bool = False, **_: Any) -> tuple[str, str, int]:
        """
        Record 'cmd' and 'su' instead of running 'cmd'.

        Args:
            cmd: The command to record.
            su: The 'su' argument value to record.

        Returns:
            Empty standard output and standard error, and exit code 0.
        """

        self.cmds.append(("run", cmd, su))
        return "", "", 0

    def run_verify(self, cmd: str, su: bool = False, **_: Any) -> tuple[str, str]:
        """
        Record 'cmd' and 'su' instead of running 'cmd'.

        Args:
            cmd: The command to record.
            su: The 'su' argument value to record.

        Returns:
            Empty standard output and standard error.
        """

        self.cmds.append(("run_verify", cmd, su))
        return "", ""

def _mock_mount_debugfs(monkeypatch: pytest.MonkeyPatch, module: ModuleType,
                        fail: bool = False) -> list[bool]:
    """
    Replace 'mount_debugfs()' in 'module' with a fake that records its 'su' argument value.

    Args:
        monkeypatch: The pytest fixture for monkeypatching.
        module: The module whose 'FSHelpers.mount_debugfs()' to replace.
        fail: Whether the fake should raise 'Error' after recording the 'su' argument value.

    Returns:
        The list the fake appends the 'su' argument value of every call to.
    """

    calls: list[bool] = []

    def _mount_debugfs(mnt: Path | str = "", pman: Any = None,
                       su: bool = False) -> tuple[Path, bool]:
        """
        Record 'su' and pretend that debugfs was mounted at '_MNTPOINT'.

        Args:
            mnt: The mount point argument, ignored.
            pman: The process manager argument, ignored.
            su: The 'su' argument value to record.

        Returns:
            The mount point and 'True'.

        Raises:
            Error: If 'fail' is 'True'.
        """

        _ = mnt, pman
        calls.append(su)
        if fail:
            raise Error("Fake mount failure")
        return _MNTPOINT, True

    monkeypatch.setattr(module.FSHelpers, "mount_debugfs", _mount_debugfs)
    return calls

def test_ftrace_mount(monkeypatch: pytest.MonkeyPatch):
    """Test that 'FTrace' mounts debugfs with superuser privileges."""

    pman = _FakeProcessManager()
    calls = _mock_mount_debugfs(monkeypatch, _FTrace, fail=True)

    with pytest.raises(Error, match="Fake mount failure"):
        _FTrace.FTrace(pman, 0)
    assert calls == [True]

class _NoFTraceProcessManager(_FakeProcessManager):
    """A fake process manager without the ftrace files."""

    def is_file(self, path: Path, su: bool = False) -> bool:
        """
        Pretend that the file does not exist.

        Args:
            path: The path to check, ignored.
            su: The 'su' argument value, ignored.

        Returns:
            'False'.
        """

        _ = path, su
        return False

def test_ftrace_init_failure_umount(monkeypatch: pytest.MonkeyPatch):
    """Test that 'FTrace' unmounts the debugfs it mounted when its constructor fails."""

    pman = _NoFTraceProcessManager()
    _mock_mount_debugfs(monkeypatch, _FTrace)

    with pytest.raises(ErrorNotSupported, match="ftrace file"):
        _FTrace.FTrace(pman, 0)
    assert pman.cmds == [_UMOUNT_CMD]

def test_raw_data_provider_mount(monkeypatch: pytest.MonkeyPatch):
    """Test that 'DrvRawDataProviderBase' mounts and unmounts debugfs with superuser privileges."""

    pman = _FakeProcessManager()
    calls = _mock_mount_debugfs(monkeypatch, _RawDataProvider)
    dev = SimpleNamespace(info={"devid": "fake", "descr": "Fake device"}, dmesg_obj=None)

    provider = _RawDataProvider.DrvRawDataProviderBase(dev, pman, (0, 0), drvinfo={})
    assert calls == [True]

    provider.close()
    assert pman.cmds == [_UMOUNT_CMD]

def test_ftrace_umount():
    """Test that 'FTrace.close()' unmounts the debugfs it mounted, and only once."""

    pman = _FakeProcessManager()
    ftrace = _FTrace.FTrace.__new__(_FTrace.FTrace)
    ftrace._pman = pman
    ftrace._reader = None
    ftrace._disable_tracing = False
    ftrace._debugfs_mntpoint = _MNTPOINT
    ftrace._unmount_debugfs = True

    ftrace.close()
    ftrace.close()
    assert pman.cmds == [_UMOUNT_CMD]

def test_raw_data_provider_umount():
    """Test that 'DrvRawDataProviderBase.close()' unmounts the debugfs it mounted, and only once."""

    pman = _FakeProcessManager()
    cls = _RawDataProvider.DrvRawDataProviderBase
    provider = cls.__new__(cls)
    provider.dev = None
    provider._pman = pman
    provider.drvobjs = []
    provider.debugfs_mntpoint = _MNTPOINT
    provider._unmount_debugfs = True

    provider.close()
    provider.close()
    assert pman.cmds == [_UMOUNT_CMD]

class _FailingProcessManager(_FakeProcessManager):
    """A fake process manager that fails all commands it records."""

    def run_verify(self, cmd: str, su: bool = False, **kwargs: Any) -> NoReturn:
        """
        Record 'cmd' and 'su', and fail.

        Args:
            cmd: The command to record.
            su: The 'su' argument value to record.
            **kwargs: The other 'run_verify()' arguments.

        Raises:
            Error: Always, as if 'cmd' failed.
        """

        super().run_verify(cmd, su=su, **kwargs)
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
    assert pman.cmds == [_UMOUNT_CMD]
    assert warnings == ["Command 'umount '/tmp/wult test/debugfs'' failed"]
