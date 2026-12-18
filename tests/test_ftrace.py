# vim: ts=4 sw=4 tw=100 et ai si
#
# Copyright (C) 2026 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause
#
# Author: Artem Bityutskiy <artem.bityutskiy@linux.intel.com>

"""Tests for the '_FTrace' module."""

from __future__ import annotations

import typing
from pathlib import Path

import pytest
from pepclibs.helperlibs.Exceptions import Error

from wultlibs import _FTrace

if typing.TYPE_CHECKING:
    from typing import Any, NoReturn, Self

class _FakeFObj:
    """A fake file object that reads "0" and discards the written data."""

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
            The "0" string.
        """

        return "0"

    def write(self, data: str) -> int:
        """
        Discard 'data'.

        Args:
            data: The data to discard.

        Returns:
            The length of 'data'.
        """

        return len(data)

class _FakeReader:
    """A fake trace reader process."""

    pid = 1234

    def wait(self, **_: Any) -> NoReturn:
        """
        Fail, so that the test does not need trace data.

        Raises:
            Error: Always.
        """

        raise Error("Fake reader failure")

    def close(self):
        """Close the fake process."""

class _FakeProcessManager:
    """A fake process manager that records the 'su' argument values of its methods."""

    def __init__(self):
        """Initialize a class instance."""

        self.hostmsg = ""
        self.calls: list[tuple[str, bool]] = []

    def is_file(self, _: Path, su: bool = False) -> bool:
        """
        Record 'su'.

        Args:
            su: The 'su' argument value to record.

        Returns:
            'True'.
        """

        self.calls.append(("is_file", su))
        return True

    def open(self, _: Path, __: str, su: bool = False) -> _FakeFObj:
        """
        Record 'su'.

        Args:
            su: The 'su' argument value to record.

        Returns:
            A fake file object.
        """

        self.calls.append(("open", su))
        return _FakeFObj()

    def run_async(self, _: str, su: bool = False) -> _FakeReader:
        """
        Record 'su'.

        Args:
            su: The 'su' argument value to record.

        Returns:
            A fake trace reader process.
        """

        self.calls.append(("run_async", su))
        return _FakeReader()

    def run_verify(self, _: str, su: bool = False) -> tuple[str, str]:
        """
        Record 'su'.

        Args:
            su: The 'su' argument value to record.

        Returns:
            Empty standard output and standard error.
        """

        self.calls.append(("run_verify", su))
        return "", ""

def test_ftrace_su(monkeypatch: pytest.MonkeyPatch):
    """Test that 'FTrace' accesses ftrace and runs the trace reader with superuser privileges."""

    fake_pman = _FakeProcessManager()

    def _mount_debugfs(mnt: Path | str = "", pman: Any = None,
                       su: bool = False) -> tuple[Path, bool]:
        """
        Record 'su' and pretend that debugfs was mounted.

        Args:
            mnt: The mount point argument, ignored.
            pman: The process manager argument, ignored.
            su: The 'su' argument value to record.

        Returns:
            The debugfs mount point and 'True'.
        """

        _ = mnt, pman
        fake_pman.calls.append(("mount_debugfs", su))
        return Path("/sys/kernel/debug"), True

    def _signal(*_: Any, su: bool = False, **__: Any) -> list[Any]:
        """
        Record 'su'.

        Args:
            su: The 'su' argument value to record.

        Returns:
            An empty list.
        """

        fake_pman.calls.append(("signal", su))
        return []

    monkeypatch.setattr(_FTrace.FSHelpers, "mount_debugfs", _mount_debugfs)
    monkeypatch.setattr(_FTrace.ProcHelpers, "signal_processes", _signal)
    monkeypatch.setattr(_FTrace.ProcHelpers, "signal_pids", _signal)

    ftrace = _FTrace.FTrace(fake_pman, 0)
    ftrace.enable_event("power/cpu_idle")
    with pytest.raises(Error, match="Fake reader failure"):
        next(ftrace.getlines())
    ftrace.close()

    names = {name for name, _ in fake_pman.calls}
    assert names == {"mount_debugfs", "is_file", "open", "run_async", "signal", "run_verify"}
    assert [call for call in fake_pman.calls if not call[1]] == []
