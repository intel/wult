#
# vim: ts=4 sw=4 tw=100 et ai si
#
# Copyright (C) 2026 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause
#
# Author: Artem Bityutskiy <artem.bityutskiy@linux.intel.com>

"""Test that the tests import the 'wult' modules from the source tree they belong to."""

from __future__ import annotations

from pathlib import Path

import wulttools


def test_wulttools_from_source_tree():
    """Test that 'wulttools' is imported from the source tree of the tests."""

    srcdir = Path(__file__).resolve().parents[1]
    pkgpath = Path(wulttools.__file__).resolve()

    assert pkgpath.is_relative_to(srcdir), \
           f"'wulttools' is imported from '{pkgpath}', not from the source tree '{srcdir}'"
