# vim: ts=4 sw=4 tw=100 et ai si
#
# Copyright (C) 2026 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause
#
# Author: Artem Bityutskiy <artem.bityutskiy@linux.intel.com>

"""Test that error messages include the values they refer to."""

# pylint: disable=protected-access

from __future__ import annotations

import typing

import pytest
from pepclibs.helperlibs.Exceptions import Error, ErrorNotFound

from wultlibs import _RawDataProvider
from wulttools.ndl import _NdlStart

if typing.TYPE_CHECKING:
    from typing import Any

def test_ldist_error_message(monkeypatch: pytest.MonkeyPatch):
    """Test that the launch distance range error message includes the provided value."""

    cls = _RawDataProvider.RawDataProviderBase
    prov = cls.__new__(cls)
    prov.ldist = (5, 5)
    monkeypatch.setattr(prov, "ldist_limits", (1000, 2000), raising=False)

    with pytest.raises(Error, match="Provided launch disatnce: 5.0ns"):
        prov._adjust_and_validate_ldist()

class _FakeCPUInfo:
    """A fake 'CPUInfo' object for a system with CPUs 0 and 1 on node 0 and package 0."""

    def get_cpus(self) -> list[int]:
        """
        Return all CPU numbers.

        Returns:
            The CPU numbers.
        """

        return [0, 1]

    def get_tline_by_cpu(self, *_: Any, **__: Any) -> dict[str, int]:
        """
        Return the topology line of a CPU.

        Returns:
            The topology line with the node and package numbers.
        """

        return {"node": 0, "package": 0}

    def nodes_to_cpus(self, **_: Any) -> list[int]:
        """
        Return the CPU numbers of NUMA nodes.

        Returns:
            The CPU numbers.
        """

        return [0, 1]

    def packages_to_cpus(self, **_: Any) -> list[int]:
        """
        Return the CPU numbers of packages.

        Returns:
            The CPU numbers.
        """

        return [0, 1]

def test_no_remote_cpus_error_message(monkeypatch: pytest.MonkeyPatch):
    """Test that the "no remote CPUs" error message includes the NIC name."""

    monkeypatch.setattr(_NdlStart, "_get_local_cpus", lambda *_: [0, 1])
    pman = type("_FakePman", (), {"hostmsg": " on host 'sut'"})()

    with pytest.raises(ErrorNotFound, match="NIC 'eth0' on host 'sut'"):
        _NdlStart._get_remote_cpus(pman, "eth0", _FakeCPUInfo())
