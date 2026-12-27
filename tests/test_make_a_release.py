#
# vim: ts=4 sw=4 tw=100 et ai si
#
# Copyright (C) 2026 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause
#
# Author: Artem Bityutskiy <artem.bityutskiy@linux.intel.com>

"""Test the Tab completion of the 'make-a-release' tool options."""

# pylint: disable=protected-access

from __future__ import annotations

from pepclibs.helperlibs import ArgParse

from wulttools import _MakeARelease


def test_skip_completer():
    """
    Test that the '--skip' option completes the step names, and skips the names that the typed list
    already has.
    """

    parser = _MakeARelease._build_arguments_parser()
    for action in parser._actions:
        if "--skip" in action.option_strings:
            break
    else:
        raise AssertionError("No '--skip' option")

    completer = getattr(action, "completer", None)
    assert isinstance(completer, ArgParse.ListCompleter), f"Bad '--skip' completer {completer}"

    completions = tuple(completer(""))
    assert completions == ("branch-check", "remotes-check", "uncommitted-check"), \
           f"Bad '--skip' completions of '': {completions}"

    completions = tuple(completer("remotes-check,"))
    assert completions == ("remotes-check,branch-check", "remotes-check,uncommitted-check"), \
           f"Bad '--skip' completions of 'remotes-check,': {completions}"
