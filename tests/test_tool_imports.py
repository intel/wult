#
# vim: ts=4 sw=4 tw=100 et ai si
#
# Copyright (C) 2026 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause
#
# Author: Artem Bityutskiy <artem.bityutskiy@linux.intel.com>

"""Test that importing the wult tool modules does not change the shared logger."""

from __future__ import annotations

import importlib
import sys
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
    from typing import Final

# The tool modules that use the shared logger.
_TOOL_MODULES: Final = (InstallWult, _MakeARelease, _ExerciseSut, _Ndl, _Pbe, _Wult)

@pytest.mark.parametrize("module", _TOOL_MODULES, ids=lambda module: module.__name__)
def test_import_keeps_logger(module: ModuleType, monkeypatch: pytest.MonkeyPatch):
    """
    Test that importing a tool module does not change the level, the handlers, the prefix, or
    the debug module names of the shared logger.

    Args:
        module: The tool module to import.
        monkeypatch: The pytest monkeypatch fixture.
    """

    log = Logging.getLogger(Logging.MAIN_LOGGER_NAME)
    level = log.level
    handlers = log.handlers.copy()
    prefix = log.prefix
    debug_module_names = log.debug_module_names

    # The logger configuration reads '-q' from the command line and sets the 'WARNING' level.
    # It also reads the '--debug-modules' value.
    monkeypatch.setattr(sys, "argv", [sys.argv[0], "-q", "--debug-modules", "Foo"])

    try:
        importlib.reload(module)

        assert log.level == level, \
               f"Importing '{module.__name__}' changed the logger level from {level} to " \
               f"{log.level}"
        assert log.handlers == handlers, \
               f"Importing '{module.__name__}' replaced the logger handlers"
        assert log.prefix == prefix, \
               f"Importing '{module.__name__}' changed the logger prefix from '{prefix}' to " \
               f"'{log.prefix}'"
        assert log.debug_module_names == debug_module_names, \
               f"Importing '{module.__name__}' changed the debug module names"
    finally:
        log.setLevel(level)
        log.handlers = handlers
        log.prefix = prefix
        log.debug_module_names = debug_module_names
