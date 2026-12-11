# AGENTS.md: native Rust parser

Extra instructions for work under `native/`. The root `AGENTS.md` applies as well.
Background on the design is in `native/libcst/README.md`; read it before changing the
grammar or node types.

## Layout

| Path | What it is |
|---|---|
| `libcst/src/tokenizer/` | Tokenizer |
| `libcst/src/parser/grammar.rs` | PEG grammar (rust-peg), a translation of CPython's `Grammar/python.gram` |
| `libcst/src/parser/errors.rs` | Parser error types |
| `libcst/src/nodes/` | Rust CST nodes (`#[cst_node]` produces a `DeflatedFoo` and a `Foo` for each) |
| `libcst/src/py.rs` | PyO3 bindings exposed as `libcst.native` |
| `libcst/tests/fixtures/` | Round-trip fixtures (parsed and printed back byte-for-byte) |
| `libcst/tests/parser_roundtrip.rs` | Runs the fixtures |
| `libcst_derive/` | Proc macros (`cst_node`, `Inflate`, `IntoPy`, …) |

## Commands (run from the repo root)

```sh
cargo fmt --all --manifest-path=native/Cargo.toml
cargo clippy --manifest-path=native/Cargo.toml --all-targets --all-features
cargo test --manifest-path=native/Cargo.toml --release
cargo test --manifest-path=native/Cargo.toml --release --no-default-features   # without Python
```

After any Rust change, also run the Python test suite (`uv run poe test`). `uv run`
rebuilds the extension by itself.

## Rules

- Stay close to the CPython grammar. When you add or change a rule, mention the
  matching rule from CPython's `python.gram` in a comment or in the PR.
- Whitespace belongs to exactly one node. `Inflate` must assign all whitespace. The
  top-most node owns it; between siblings the left one owns it, except trailing commas
  and closing parentheses (see `inflate_element`).
- Fields on `Foo` must match the Python node class in `libcst/_nodes/`. If you change
  one, change the other and regenerate the code (root `AGENTS.md`, Codegen).
- New syntax: add a round-trip fixture in `libcst/tests/fixtures/` in addition to the
  Python tests.
- No `unsafe`, no new crate dependencies, and no PyO3 version bumps unless the backlog
  item asks for them.
- `cargo clippy` must be clean. Do not silence lints with `#[allow]` without a comment
  explaining why.
