# Copyright (c) Meta Platforms, Inc. and affiliates.
#
# This source code is licensed under the MIT license found in the
# LICENSE file in the root directory of this source tree.

import ast
import pickle
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

import libcst
from libcst._add_slots import add_slots
from libcst.testing.utils import UnitTest


# this test class needs to be defined at module level to test pickling.
@add_slots
@dataclass(frozen=True)
class A:
    x: int
    y: str

    Z: ClassVar[int] = 5


class AddSlotsTest(UnitTest):
    def test_pickle(self) -> None:
        a = A(1, "foo")
        self.assertEqual(a, pickle.loads(pickle.dumps(a)))
        object.__delattr__(a, "y")
        self.assertEqual(a.x, pickle.loads(pickle.dumps(a)).x)

    def test_prevents_slots_overlap(self) -> None:
        class A:
            __slots__ = ("x",)

        class B(A):
            __slots__ = ("z",)

        @add_slots
        @dataclass
        class C(B):
            x: int
            y: str
            z: bool

        self.assertSequenceEqual(C.__slots__, ("y",))

    def test_no_zero_argument_super_in_slotted_nodes(self) -> None:
        # add_slots rebuilds the class, so the implicit __class__ cell used by
        # zero-argument super() still points to the original class, and the call
        # fails at runtime. Slotted node classes must pass the class explicitly.
        nodes_dir = Path(libcst.__file__).parent / "_nodes"
        offenders = []
        for path in sorted(nodes_dir.glob("*.py")):
            tree = ast.parse(path.read_text(), filename=str(path))
            for cls in ast.walk(tree):
                if not isinstance(cls, ast.ClassDef) or not any(
                    isinstance(d, ast.Name) and d.id == "add_slots"
                    for d in cls.decorator_list
                ):
                    continue
                for node in ast.walk(cls):
                    if (
                        isinstance(node, ast.Call)
                        and isinstance(node.func, ast.Name)
                        and node.func.id == "super"
                        and not node.args
                    ):
                        offenders.append(f"{path.name}:{node.lineno} ({cls.name})")
        self.assertEqual(offenders, [])
