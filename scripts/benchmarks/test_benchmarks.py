# Copyright (c) Meta Platforms, Inc. and affiliates.
#
# This source code is licensed under the MIT license found in the
# LICENSE file in the root directory of this source tree.

"""
Benchmarks for libcst's Python code, measured by CodSpeed in CI
(``.github/workflows/codspeed.yml``).

Run them locally with ``uv run --group benchmark poe benchmark``. They use pytest
and ``pytest-codspeed`` (the ``benchmark`` dependency group); the test suite itself
stays on unittest, and ``poe test`` does not run these.

The input is ``data/expression.py``: a frozen copy of ``libcst/_nodes/expression.py``
at commit 83f6592a49f1071f7f31a6d96c68d38e8380ded9. Never update it, and never read a
live libcst module instead: results of two commits are only comparable if the input
is the same.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Protocol, TypeVar

import libcst as cst
import libcst.matchers as m
from libcst.metadata import MetadataWrapper, PositionProvider, ScopeProvider

_T = TypeVar("_T")


class Benchmark(Protocol):
    """
    The ``benchmark`` fixture of pytest-codspeed. Typed here so that pyre does not
    need pytest: it calls ``func`` under measurement and returns its result.
    """

    def __call__(self, func: Callable[[], _T]) -> _T: ...


SOURCE: str = (Path(__file__).parent / "data" / "expression.py").read_text(
    encoding="utf-8"
)
MODULE: cst.Module = cst.parse_module(SOURCE)


class RenameNames(cst.CSTTransformer):
    """Changes every ``Name`` node, so the whole tree is rebuilt."""

    def leave_Name(self, original_node: cst.Name, updated_node: cst.Name) -> cst.Name:
        return updated_node.with_changes(value=updated_node.value + "_")


def test_parse_module(benchmark: Benchmark) -> None:
    module = benchmark(lambda: cst.parse_module(SOURCE))
    assert module.code == SOURCE


def test_module_code(benchmark: Benchmark) -> None:
    code = benchmark(lambda: MODULE.code)
    assert code == SOURCE


def test_empty_visitor(benchmark: Benchmark) -> None:
    benchmark(lambda: MODULE.visit(cst.CSTVisitor()))


def test_transformer_rename_names(benchmark: Benchmark) -> None:
    module = benchmark(lambda: MODULE.visit(RenameNames()))
    assert module.code != SOURCE


def test_matchers_findall(benchmark: Benchmark) -> None:
    calls = benchmark(lambda: m.findall(MODULE, m.Call(func=m.Name())))
    assert len(calls) > 0


def test_resolve_scope_provider(benchmark: Benchmark) -> None:
    # A new wrapper every time: a wrapper caches what it resolved. Skipping the copy
    # keeps the deep copy of the module out of the measurement.
    scopes = benchmark(
        lambda: MetadataWrapper(MODULE, unsafe_skip_copy=True).resolve(ScopeProvider)
    )
    assert len(scopes) > 0


def test_resolve_position_provider(benchmark: Benchmark) -> None:
    positions = benchmark(
        lambda: MetadataWrapper(MODULE, unsafe_skip_copy=True).resolve(PositionProvider)
    )
    assert len(positions) > 0
