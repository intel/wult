#
# vim: ts=4 sw=4 tw=100 et ai si
#
# Copyright (C) 2026 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause
#
# Author: Artem Bityutskiy <artem.bityutskiy@linux.intel.com>

"""Test the Ctrl-C handling of the 'main()' functions of the wult tools."""

from __future__ import annotations

import typing

import pytest
from pepclibs.helperlibs import Logging

from wulttools import InstallWult, _MakeARelease
from wulttools.exercisesut import _ExerciseSut
from wulttools.ndl import _Ndl
from wulttools.pbe import _Pbe
from wulttools.wult import _Wult

if typing.TYPE_CHECKING:
    from types import ModuleType
    from typing import Any, Final

# The tool modules with a 'main()' function.
_TOOL_MODULES: Final = (InstallWult, _MakeARelease, _ExerciseSut, _Ndl, _Pbe, _Wult)

@pytest.mark.parametrize("module", _TOOL_MODULES, ids=lambda module: module.__name__)
def test_keyboard_interrupt(module: ModuleType, monkeypatch: pytest.MonkeyPatch):
    """
    Test that 'main()' returns exit code 130 on Ctrl-C.

    Args:
        module: The tool module to test.
        monkeypatch: The pytest monkeypatch fixture.
    """

    def _interrupt(*args: Any, **kwargs: Any):
        """
        Raise 'KeyboardInterrupt', as Ctrl-C does.

        Args:
            *args: Ignored.
            **kwargs: Ignored.

        Raises:
            KeyboardInterrupt: Always.
        """

        raise KeyboardInterrupt

    monkeypatch.setattr(Logging.Logger, "configure", _interrupt)

    exitcode = module.main()
    assert exitcode == 130, f"'{module.__name__}.main()' returned {exitcode}, expected 130"
