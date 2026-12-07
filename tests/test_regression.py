#!/usr/bin/env python3
"""Standard unittest wrapper around `tests/run_regression.py`.

Enables `python -m unittest discover -s tests -v` to discover and execute every
offline regression group as an individual `unittest.TestCase` test method.
"""

from __future__ import annotations

import pathlib
import sys
import unittest
from typing import Callable

TESTS_DIR = pathlib.Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

import run_regression  # noqa: E402


class RegressionTestSuite(unittest.TestCase):
    """Thin unittest.TestCase adapter exposing each group in run_regression.TEST_GROUPS."""


def _make_test_method(fn: Callable[[], None]) -> Callable[[unittest.TestCase], None]:
    def _test(self: unittest.TestCase) -> None:
        fn()

    return _test


for _group_id, _desc, _fn in run_regression.TEST_GROUPS:
    _method_name = f"test_{_group_id}"
    _method = _make_test_method(_fn)
    _method.__name__ = _method_name
    _method.__doc__ = _desc
    setattr(RegressionTestSuite, _method_name, _method)


if __name__ == "__main__":
    unittest.main()
