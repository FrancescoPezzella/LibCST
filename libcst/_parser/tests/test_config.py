# Copyright (c) Meta Platforms, Inc. and affiliates.
#
# This source code is licensed under the MIT license found in the
# LICENSE file in the root directory of this source tree.

# pyre-strict
import libcst as cst
from libcst._parser.parso.utils import PythonVersionInfo
from libcst._parser.types.config import _pick_compatible_python_version
from libcst.testing.utils import data_provider, UnitTest


class ConfigTest(UnitTest):
    def test_pick_compatible(self) -> None:
        self.assertEqual(
            PythonVersionInfo(3, 1), _pick_compatible_python_version("3.2")
        )
        self.assertEqual(
            PythonVersionInfo(3, 1), _pick_compatible_python_version("3.1")
        )
        self.assertEqual(
            PythonVersionInfo(3, 9), _pick_compatible_python_version("3.9")
        )
        self.assertEqual(
            PythonVersionInfo(3, 10), _pick_compatible_python_version("3.10")
        )
        self.assertEqual(
            PythonVersionInfo(3, 14), _pick_compatible_python_version("3.14")
        )
        self.assertEqual(
            PythonVersionInfo(3, 15), _pick_compatible_python_version("3.15")
        )
        self.assertEqual(
            PythonVersionInfo(3, 15), _pick_compatible_python_version("4.0")
        )
        with self.assertRaisesRegex(
            ValueError,
            (
                r"No version found older than 1\.0 \(PythonVersionInfo\("
                + r"major=1, minor=0\)\) while running on"
            ),
        ):
            _pick_compatible_python_version("1.0")


class DefaultNewlineConfigTest(UnitTest):
    @data_provider(
        (
            # (source, configured default_newline, expected default_newline)
            ("x = 1\r\n", "\n", "\n"),
            ("x = 1\n", "\r\n", "\r\n"),
            ("x = 1\n", "\r", "\r"),
            ("x = 1\ny = 2\r\n", "\r\n", "\r\n"),
            ("x = 1", "\r\n", "\r\n"),
            ("", "\r\n", "\r\n"),
        )
    )
    def test_configured_default_newline(
        self, source: str, newline: str, expected: str
    ) -> None:
        module = cst.parse_module(
            source, cst.PartialParserConfig(default_newline=newline)
        )
        self.assertEqual(module.default_newline, expected)
        # The configured value must not change how the source round-trips.
        self.assertEqual(module.code, source)

    @data_provider(
        (
            # (source, expected detected default_newline)
            ("x = 1\n", "\n"),
            ("x = 1\r\n", "\r\n"),
            ("x = 1", "\n"),
        )
    )
    def test_detected_default_newline(self, source: str, expected: str) -> None:
        module = cst.parse_module(source)
        self.assertEqual(module.default_newline, expected)
        self.assertEqual(module.code, source)

    def test_configured_default_newline_used_for_new_code(self) -> None:
        module = cst.parse_module(
            "x = 1\r\n", cst.PartialParserConfig(default_newline="\n")
        )
        new_module = module.with_changes(
            body=[*module.body, cst.parse_statement("y = 2")]
        )
        self.assertEqual(new_module.code, "x = 1\r\ny = 2\n")
