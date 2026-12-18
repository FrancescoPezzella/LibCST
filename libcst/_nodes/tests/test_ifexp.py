# Copyright (c) Meta Platforms, Inc. and affiliates.
#
# This source code is licensed under the MIT license found in the
# LICENSE file in the root directory of this source tree.

from collections.abc import Callable

import libcst as cst
from libcst import parse_expression
from libcst._nodes.tests.base import CSTNodeTest
from libcst.metadata import CodeRange
from libcst.testing.utils import data_provider


class IfExpTest(CSTNodeTest):
    @data_provider(
        (
            # Simple if experessions
            (
                cst.IfExp(
                    body=cst.Name("foo"), test=cst.Name("bar"), orelse=cst.Name("baz")
                ),
                "foo if bar else baz",
            ),
            # Parenthesized if expressions
            (
                cst.IfExp(
                    lpar=(cst.LeftParen(),),
                    body=cst.Name("foo"),
                    test=cst.Name("bar"),
                    orelse=cst.Name("baz"),
                    rpar=(cst.RightParen(),),
                ),
                "(foo if bar else baz)",
            ),
            (
                cst.IfExp(
                    body=cst.Name(
                        "foo", lpar=(cst.LeftParen(),), rpar=(cst.RightParen(),)
                    ),
                    whitespace_before_if=cst.SimpleWhitespace(""),
                    whitespace_after_if=cst.SimpleWhitespace(""),
                    test=cst.Name(
                        "bar", lpar=(cst.LeftParen(),), rpar=(cst.RightParen(),)
                    ),
                    whitespace_before_else=cst.SimpleWhitespace(""),
                    whitespace_after_else=cst.SimpleWhitespace(""),
                    orelse=cst.Name(
                        "baz", lpar=(cst.LeftParen(),), rpar=(cst.RightParen(),)
                    ),
                ),
                "(foo)if(bar)else(baz)",
                CodeRange((1, 0), (1, 21)),
            ),
            (
                cst.IfExp(
                    body=cst.Name("foo"),
                    whitespace_before_if=cst.SimpleWhitespace(" "),
                    whitespace_after_if=cst.SimpleWhitespace(" "),
                    test=cst.Name("bar"),
                    whitespace_before_else=cst.SimpleWhitespace(" "),
                    whitespace_after_else=cst.SimpleWhitespace(""),
                    orelse=cst.IfExp(
                        body=cst.SimpleString("''"),
                        whitespace_before_if=cst.SimpleWhitespace(""),
                        test=cst.Name("bar"),
                        orelse=cst.Name("baz"),
                    ),
                ),
                "foo if bar else''if bar else baz",
                CodeRange((1, 0), (1, 32)),
            ),
            (
                cst.GeneratorExp(
                    elt=cst.IfExp(
                        body=cst.Name("foo"),
                        test=cst.Name("bar"),
                        orelse=cst.SimpleString("''"),
                        whitespace_after_else=cst.SimpleWhitespace(""),
                    ),
                    for_in=cst.CompFor(
                        target=cst.Name("_"),
                        iter=cst.Name("_"),
                        whitespace_before=cst.SimpleWhitespace(""),
                    ),
                ),
                "(foo if bar else''for _ in _)",
                CodeRange((1, 1), (1, 28)),
            ),
            # Make sure that spacing works
            (
                cst.IfExp(
                    lpar=(cst.LeftParen(whitespace_after=cst.SimpleWhitespace(" ")),),
                    body=cst.Name("foo"),
                    whitespace_before_if=cst.SimpleWhitespace("  "),
                    whitespace_after_if=cst.SimpleWhitespace("  "),
                    test=cst.Name("bar"),
                    whitespace_before_else=cst.SimpleWhitespace("  "),
                    whitespace_after_else=cst.SimpleWhitespace("  "),
                    orelse=cst.Name("baz"),
                    rpar=(cst.RightParen(whitespace_before=cst.SimpleWhitespace(" ")),),
                ),
                "( foo  if  bar  else  baz )",
                CodeRange((1, 2), (1, 25)),
            ),
            # A float that starts with a dot can follow a keyword without a space
            (
                cst.IfExp(
                    body=cst.Name("_"),
                    test=cst.Name("_"),
                    orelse=cst.Float(".0"),
                    whitespace_after_else=cst.SimpleWhitespace(""),
                ),
                "_ if _ else.0",
            ),
            (
                cst.IfExp(
                    body=cst.Name("_"),
                    whitespace_after_if=cst.SimpleWhitespace(""),
                    test=cst.Imaginary(".0j"),
                    orelse=cst.Name("_"),
                ),
                "_ if.0j else _",
            ),
            # A parenthesized if expression can touch a keyword
            (
                cst.IfExp(
                    body=cst.Name("_"),
                    whitespace_after_if=cst.SimpleWhitespace(""),
                    test=cst.IfExp(
                        lpar=(cst.LeftParen(),),
                        body=cst.Name("_"),
                        test=cst.Name("_"),
                        orelse=cst.Name("_"),
                        rpar=(cst.RightParen(),),
                    ),
                    orelse=cst.Name("_"),
                ),
                "_ if(_ if _ else _) else _",
            ),
            (
                cst.IfExp(
                    body=cst.Name("_"),
                    test=cst.Name("_"),
                    whitespace_after_else=cst.SimpleWhitespace(""),
                    orelse=cst.IfExp(
                        lpar=(cst.LeftParen(),),
                        body=cst.Name("_"),
                        test=cst.Name("_"),
                        orelse=cst.Name("_"),
                        rpar=(cst.RightParen(),),
                    ),
                ),
                "_ if _ else(_ if _ else _)",
            ),
            (
                cst.IfExp(
                    body=cst.IfExp(
                        lpar=(cst.LeftParen(),),
                        body=cst.Name("_"),
                        test=cst.Name("_"),
                        orelse=cst.Name("_"),
                        rpar=(cst.RightParen(),),
                    ),
                    whitespace_before_if=cst.SimpleWhitespace(""),
                    test=cst.Name("_"),
                    orelse=cst.Name("_"),
                ),
                "(_ if _ else _)if _ else _",
            ),
        )
    )
    def test_valid(
        self, node: cst.CSTNode, code: str, position: CodeRange | None = None
    ) -> None:
        self.validate_node(node, code, parse_expression, expected_position=position)

    @data_provider(
        (
            (
                lambda: cst.IfExp(
                    cst.Name("bar"),
                    cst.Name("foo"),
                    cst.Name("baz"),
                    lpar=(cst.LeftParen(),),
                ),
                "left paren without right paren",
            ),
            (
                lambda: cst.IfExp(
                    cst.Name("bar"),
                    cst.Name("foo"),
                    cst.Name("baz"),
                    rpar=(cst.RightParen(),),
                ),
                "right paren without left paren",
            ),
            # Only a float that starts with a dot can touch the keyword
            (
                lambda: cst.IfExp(
                    body=cst.Name("_"),
                    test=cst.Name("_"),
                    orelse=cst.Float("0.0"),
                    whitespace_after_else=cst.SimpleWhitespace(""),
                ),
                "Must have at least one space after 'else' keyword.",
            ),
            (
                lambda: cst.IfExp(
                    body=cst.Name("_"),
                    test=cst.Integer("0"),
                    orelse=cst.Name("_"),
                    whitespace_after_if=cst.SimpleWhitespace(""),
                ),
                "Must have at least one space after 'if' keyword.",
            ),
            # An if expression without parentheses still needs the space
            (
                lambda: cst.IfExp(
                    body=cst.Name("_"),
                    test=cst.Name("_"),
                    orelse=cst.IfExp(
                        body=cst.Name("_"), test=cst.Name("_"), orelse=cst.Name("_")
                    ),
                    whitespace_after_else=cst.SimpleWhitespace(""),
                ),
                "Must have at least one space after 'else' keyword.",
            ),
            (
                lambda: cst.IfExp(
                    body=cst.IfExp(
                        body=cst.Name("_"), test=cst.Name("_"), orelse=cst.Name("_")
                    ),
                    test=cst.Name("_"),
                    orelse=cst.Name("_"),
                    whitespace_before_if=cst.SimpleWhitespace(""),
                ),
                "Must have at least one space before 'if' keyword.",
            ),
        )
    )
    def test_invalid(
        self, get_node: Callable[[], cst.CSTNode], expected_re: str
    ) -> None:
        self.assert_invalid(get_node, expected_re)

    @data_provider(
        (
            ("_ if _ elsex\n",),
            ("_ if _ else0.0\n",),
        )
    )
    def test_keyword_touching_name_is_rejected(self, code: str) -> None:
        with self.assertRaises(cst.ParserSyntaxError):
            cst.parse_module(code)
