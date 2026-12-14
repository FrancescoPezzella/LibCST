# Copyright (c) Meta Platforms, Inc. and affiliates.
#
# This source code is licensed under the MIT license found in the
# LICENSE file in the root directory of this source tree.
#
from typing import Dict, Set

import libcst as cst
import libcst.matchers as m
from libcst.codemod._context import CodemodContext
from libcst.codemod._visitor import ContextAwareVisitor
from libcst.helpers import get_full_name_for_node

# Nodes whose body may run more than once or not at all.
_REPEATABLE_NODES = (cst.BaseCompoundStatement, cst.Lambda, cst.BaseComp)


class GatherExportsVisitor(ContextAwareVisitor):
    """
    Gathers all explicit exports in a module and stores them as attributes on the
    instance. Intended to be instantiated and passed to a :class:`~libcst.Module`
    :meth:`~libcst.CSTNode.visit` method in order to gather up information about
    exports specified in an ``__all__`` variable inside a module.

    After visiting a module the following attributes will be populated:

     explicit_exported_objects
      A sequence of strings representing objects that the module exports
      directly. Note that when ``__all__`` is absent, this attribute does not
      store default exported objects by name.

    For more information on ``__all__``, please see Python's `Modules Documentation
    <https://docs.python.org/3/tutorial/modules.html>`_.
    """

    def __init__(self, context: CodemodContext) -> None:
        super().__init__(context)
        # Track any re-exported objects in an __all__ reference and whether
        # they're defined or not
        self.explicit_exported_objects: Set[str] = set()

        # Presumably at some point in the future it would be useful to grab
        # a list of all implicitly exported objects. That would go here as
        # well and would follow Python's rule for importing objects that
        # do not start with an underscore. Because of that, I named the above
        # `explicit_exported_objects` instead of just `exported_objects` so
        # that we have a reasonable place to put implicit objects in the future.

        # Internal bookkeeping
        self._is_assigned_export: Set[cst.Tuple | cst.List | cst.Set] = set()
        self._in_assigned_export: Set[cst.Tuple | cst.List | cst.Set] = set()
        # How often each name was added, so `__all__.remove()` only drops a name
        # once its last occurrence is removed.
        self._export_counts: Dict[str, int] = {}
        # Calls that are a whole statement directly in the module body. Only
        # those run unconditionally, so only those may remove an export.
        self._module_level_calls: Set[cst.Call] = set()
        # Names added inside code that may run more than once (loops, branches,
        # functions, lambdas, comprehensions). Their count is unknown, so
        # `__all__.remove()` never drops them.
        self._repeatable_depth: int = 0
        self._repeatable_exports: Set[str] = set()

    def on_visit(self, node: cst.CSTNode) -> bool:
        if isinstance(node, _REPEATABLE_NODES):
            self._repeatable_depth += 1
        return super().on_visit(node)

    def on_leave(self, original_node: cst.CSTNode) -> None:
        super().on_leave(original_node)
        if isinstance(original_node, _REPEATABLE_NODES):
            self._repeatable_depth -= 1

    def visit_Module(self, node: cst.Module) -> bool:
        for stmt in node.body:
            if isinstance(stmt, cst.SimpleStatementLine):
                for small_stmt in stmt.body:
                    if isinstance(small_stmt, cst.Expr) and isinstance(
                        small_stmt.value, cst.Call
                    ):
                        self._module_level_calls.add(small_stmt.value)
        return True

    def visit_AnnAssign(self, node: cst.AnnAssign) -> bool:
        value = node.value
        if value:
            if self._handle_assign_target(node.target, value):
                return True
        return False

    def visit_AugAssign(self, node: cst.AugAssign) -> bool:
        if m.matches(
            node,
            m.AugAssign(
                target=m.Name("__all__"),
                operator=m.AddAssign(),
                value=m.List() | m.Tuple(),
            ),
        ):
            value = node.value
            if isinstance(value, (cst.List, cst.Tuple)):
                self._is_assigned_export.add(value)
            return True
        return False

    def visit_Assign(self, node: cst.Assign) -> bool:
        for target_node in node.targets:
            if self._handle_assign_target(target_node.target, node.value):
                return True
        return False

    def _handle_assign_target(
        self, target: cst.BaseExpression, value: cst.BaseExpression
    ) -> bool:
        target_name = get_full_name_for_node(target)
        if target_name == "__all__":
            # Assignments such as `__all__ = ["os"]`
            # or `__all__ = exports = ["os"]`
            if isinstance(value, (cst.List, cst.Tuple, cst.Set)):
                self._is_assigned_export.add(value)
                return True
        elif isinstance(target, cst.Tuple) and isinstance(value, cst.Tuple):
            # Assignments such as `__all__, x = ["os"], []`
            for element_idx, element_node in enumerate(target.elements):
                element_name = get_full_name_for_node(element_node.value)
                if element_name == "__all__":
                    element_value = value.elements[element_idx].value
                    if isinstance(element_value, (cst.List, cst.Tuple, cst.Set)):
                        self._is_assigned_export.add(value)
                        self._is_assigned_export.add(element_value)
                        return True
        return False

    def visit_Call(self, node: cst.Call) -> bool:
        # Calls such as `__all__.append("os")`, `__all__.extend(["os"])`
        # or `__all__.remove("os")`
        func = node.func
        if (
            not isinstance(func, cst.Attribute)
            or not m.matches(func.value, m.Name("__all__"))
            or len(node.args) != 1
            or node.args[0].keyword is not None
            or node.args[0].star
        ):
            return True
        method = func.attr.value
        value = node.args[0].value
        if method == "extend" and isinstance(value, (cst.List, cst.Tuple)):
            self._is_assigned_export.add(value)
            return True
        if method in ("append", "remove") and isinstance(
            value, (cst.SimpleString, cst.ConcatenatedString)
        ):
            name = value.evaluated_value
            if isinstance(name, str):
                if method == "append":
                    self._add_export(name)
                elif node in self._module_level_calls:
                    self._remove_export(name)
            return False
        return True

    def visit_List(self, node: cst.List) -> bool:
        if node in self._is_assigned_export:
            self._in_assigned_export.add(node)
            return True
        return False

    def leave_List(self, original_node: cst.List) -> None:
        self._is_assigned_export.discard(original_node)
        self._in_assigned_export.discard(original_node)

    def visit_Tuple(self, node: cst.Tuple) -> bool:
        if node in self._is_assigned_export:
            self._in_assigned_export.add(node)
            return True
        return False

    def leave_Tuple(self, original_node: cst.Tuple) -> None:
        self._is_assigned_export.discard(original_node)
        self._in_assigned_export.discard(original_node)

    def visit_Set(self, node: cst.Set) -> bool:
        if node in self._is_assigned_export:
            self._in_assigned_export.add(node)
            return True
        return False

    def leave_Set(self, original_node: cst.Set) -> None:
        self._is_assigned_export.discard(original_node)
        self._in_assigned_export.discard(original_node)

    def visit_SimpleString(self, node: cst.SimpleString) -> bool:
        self._handle_string_export(node)
        return False

    def visit_ConcatenatedString(self, node: cst.ConcatenatedString) -> bool:
        self._handle_string_export(node)
        return False

    def _handle_string_export(
        self, node: cst.SimpleString | cst.ConcatenatedString
    ) -> None:
        if self._in_assigned_export:
            name = node.evaluated_value
            if not isinstance(name, str):
                return
            self._add_export(name)

    def _add_export(self, name: str) -> None:
        self.explicit_exported_objects.add(name)
        self._export_counts[name] = self._export_counts.get(name, 0) + 1
        if self._repeatable_depth:
            self._repeatable_exports.add(name)

    def _remove_export(self, name: str) -> None:
        if name in self._repeatable_exports:
            return
        count = self._export_counts.get(name, 0) - 1
        if count > 0:
            self._export_counts[name] = count
        else:
            self._export_counts.pop(name, None)
            self.explicit_exported_objects.discard(name)
