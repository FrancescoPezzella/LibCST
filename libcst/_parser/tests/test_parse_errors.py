# Copyright (c) Meta Platforms, Inc. and affiliates.
#
# This source code is licensed under the MIT license found in the
# LICENSE file in the root directory of this source tree.


from collections.abc import Callable
from textwrap import dedent
from unittest.mock import patch

import libcst as cst
from libcst._nodes.base import CSTValidationError
from libcst.testing.utils import data_provider, UnitTest


class ParseErrorsTest(UnitTest):
    def test_parser_error_line_and_column(self) -> None:
        cases = (
            ("x = (1 2)\ny = 3\nz = 4\n", 1, 8, 9),
            ("x = 1\ny = (1 2)\nz = 3\n", 2, 8, 9),
            ("x = 1\ny = (1 2)", 2, 8, 9),
            ("x = (1\t2)\ny = 3\n", 1, 8, 10),
        )

        for source, expected_line, expected_raw_column, expected_editor_column in cases:
            with self.subTest(source=source):
                with self.assertRaises(cst.ParserSyntaxError) as cm:
                    cst.parse_module(source)

                error = cm.exception
                self.assertEqual(error.raw_line, expected_line)
                self.assertEqual(error.raw_column, expected_raw_column)
                self.assertEqual(error.editor_line, expected_line)
                self.assertEqual(error.editor_column, expected_editor_column)

    def test_tokenizer_error_line_defaults_to_first_line(self) -> None:
        with self.assertRaises(cst.ParserSyntaxError) as cm:
            cst.parse_module("'")

        self.assertEqual(cm.exception.raw_line, 1)
        self.assertEqual(cm.exception.raw_column, 0)

    def test_unmatched_closing_bracket_reports_its_location(self) -> None:
        for closing_bracket in (
            "]",
            ")",
            "}",
        ):
            with self.subTest(closing_bracket=closing_bracket):
                with self.assertRaises(cst.ParserSyntaxError) as cm:
                    cst.parse_module(
                        f"# first line\n# second line\n  {closing_bracket}\n"
                    )

                self.assertEqual(cm.exception.raw_line, 3)
                self.assertEqual(cm.exception.raw_column, 2)

    @data_provider(
        {
            # _wrapped_tokenize raises these exceptions
            "wrapped_tokenize__invalid_token": (
                lambda: cst.parse_module("'"),
                dedent(
                    """
                    Syntax Error @ 1:1.
                    "'" is not a valid token.

                    '
                    ^
                    """
                ).strip(),
            ),
            "wrapped_tokenize__expected_dedent": (
                lambda: cst.parse_module("if False:\n    pass\n  pass"),
                dedent(
                    """
                    Syntax Error @ 3:1.
                    Inconsistent indentation. Expected a dedent.

                      pass
                    ^
                    """
                ).strip(),
            ),
            "wrapped_tokenize__mismatched_braces": (
                lambda: cst.parse_module("abcd)"),
                dedent(
                    """
                    Syntax Error @ 1:5.
                    Encountered a closing brace without a matching opening brace.

                    abcd)
                        ^
                    """
                ).strip(),
            ),
            # _base_parser raises these exceptions
            "base_parser__unexpected_indent": (
                lambda: cst.parse_module("    abcd"),
                dedent(
                    """
                    Syntax Error @ 1:5.
                    Incomplete input. Unexpectedly encountered an indent.

                        abcd
                        ^
                    """
                ).strip(),
            ),
            "base_parser__unexpected_dedent": (
                lambda: cst.parse_module("if False:\n    (el for el\n"),
                dedent(
                    """
                    Syntax Error @ 3:1.
                    Incomplete input. Encountered a dedent, but expected 'in'.

                        (el for el
                                  ^
                    """
                ).strip(),
            ),
            "base_parser__multiple_possibilities": (
                lambda: cst.parse_module("try: pass"),
                dedent(
                    """
                    Syntax Error @ 2:1.
                    Incomplete input. Encountered end of file (EOF), but expected 'except', or 'finally'.

                    try: pass
                             ^
                    """
                ).strip(),
            ),
            # conversion functions raise these exceptions.
            # `_base_parser` is responsible for attaching location information.
            "convert_nonterminal__arglist_non_default_after_default": (
                lambda: cst.parse_statement("def fn(first=None, second): ..."),
                dedent(
                    """
                    Syntax Error @ 1:26.
                    Cannot have a non-default argument following a default argument.

                    def fn(first=None, second): ...
                                             ^
                    """
                ).strip(),
            ),
            "convert_nonterminal__arglist_trailing_param_star_without_comma": (
                lambda: cst.parse_statement("def fn(abc, *): ..."),
                dedent(
                    """
                    Syntax Error @ 1:14.
                    Named (keyword) arguments must follow a bare *.

                    def fn(abc, *): ...
                                 ^
                    """
                ).strip(),
            ),
            "convert_nonterminal__arglist_trailing_param_star_with_comma": (
                lambda: cst.parse_statement("def fn(abc, *,): ..."),
                dedent(
                    """
                    Syntax Error @ 1:15.
                    Named (keyword) arguments must follow a bare *.

                    def fn(abc, *,): ...
                                  ^
                    """
                ).strip(),
            ),
            "convert_nonterminal__class_arg_positional_after_keyword": (
                lambda: cst.parse_statement("class Cls(first=None, second): ..."),
                dedent(
                    """
                    Syntax Error @ 2:1.
                    Positional argument follows keyword argument.

                    class Cls(first=None, second): ...
                                                      ^
                    """
                ).strip(),
            ),
            "convert_nonterminal__class_arg_positional_expansion_after_keyword": (
                lambda: cst.parse_statement("class Cls(first=None, *second): ..."),
                dedent(
                    """
                    Syntax Error @ 2:1.
                    Positional argument follows keyword argument.

                    class Cls(first=None, *second): ...
                                                       ^
                    """
                ).strip(),
            ),
        }
    )
    def test_parser_syntax_error_str(
        self, parse_fn: Callable[[], object], expected: str
    ) -> None:
        with self.assertRaises(cst.ParserSyntaxError) as cm:
            parse_fn()
        # make sure str() doesn't blow up
        self.assertIn("Syntax Error", str(cm.exception))

    def test_native_fallible_into_py(self) -> None:
        with patch("libcst._nodes.expression.Name._validate") as await_validate:
            await_validate.side_effect = CSTValidationError("validate is broken")
            with self.assertRaises((SyntaxError, cst.ParserSyntaxError)):
                cst.parse_module("foo")
