# AGENTS.md

Instructions for AI coding agents (Claude Code, Codex, Cursor, …) working in this
repository. Humans may find it useful too.

This is a **personal fork** of [Instagram/LibCST](https://github.com/Instagram/LibCST),
maintained at `FrancescoPezzella/LibCST`. The goals of the fork are:

1. Fix open upstream bugs and issues.
2. Add changes the fork owner needs for their own use.

Work is planned in [`BACKLOG.md`](BACKLOG.md). See "Autonomous workflow" below.

## Project overview

LibCST parses Python source into a Concrete Syntax Tree that keeps all formatting
(comments, whitespace, parentheses) and allows lossless round-tripping and code
modification (codemods).

| Path | What it is |
|---|---|
| `libcst/_nodes/` | Python CST node classes (`expression.py`, `statement.py`, `whitespace.py`, …) |
| `libcst/_parser/` | Parser entrypoints. Parsing is done by the **native Rust parser** (`libcst.native`); the old pure-Python parser here is legacy |
| `native/libcst/` | Rust crate: tokenizer, PEG grammar (`src/parser/grammar.rs`), Rust node types (`src/nodes/`), Python bindings (`src/py.rs`). See `native/AGENTS.md` |
| `native/libcst_derive/` | Rust proc macros for the node types |
| `libcst/matchers/` | Matchers. `__init__.py` and `_return_types.py` are **generated**; `_matcher_base.py`, `_decorators.py`, `_visitors.py` are hand-written |
| `libcst/_typed_visitor.py` | **Generated** typed visitor. Do not edit by hand (see Codegen) |
| `libcst/codegen/` | Generators for the files above |
| `libcst/metadata/` | Metadata providers (scope analysis, positions, qualified names, …) |
| `libcst/codemod/` | Codemod framework and built-in codemods (`codemod/commands/`) |
| `libcst/helpers/`, `libcst/display/` | Helper utilities |
| `libcst/tests/`, `*/tests/` | unittest test suites, next to the code they test |
| `docs/source/` | Sphinx docs |

## Setup and commands

Requirements: a Rust toolchain (stable) and [uv](https://docs.astral.sh/uv/).

```sh
uv sync --locked --dev            # create venv and build the native extension
```

`uv run` rebuilds the native extension by itself when `.rs` / `Cargo.toml` files change
(see `[tool.uv] cache-keys` in `pyproject.toml`).

| Task | Command |
|---|---|
| Full Python test suite | `uv run poe test` |
| One test module | `uv run python -m unittest libcst._nodes.tests.test_funcdef -v` |
| One test case | `uv run python -m unittest libcst._nodes.tests.test_funcdef.FunctionDefCreationTest -v` |
| Coverage (must stay ≥ 93%) | `uv run coverage report` (after `poe test`) |
| Format | `uv run poe format` |
| Lint (flake8, ufmt, slotscheck, copyright) | `uv run poe lint` |
| Type check (pyre, Linux/macOS only) | `uv run poe typecheck` |
| Regenerate generated code | `uv run python -m libcst.codegen.generate all` |
| Rust tests | `cargo test --manifest-path=native/Cargo.toml --release` |
| Rust lint | `cargo clippy --manifest-path=native/Cargo.toml --all-targets --all-features` |
| Rust format | `cargo fmt --all --manifest-path=native/Cargo.toml` |
| Docs | `uv run --group docs poe docs` |

**Before every commit**, run whatever applies to what you changed:

- Python changed: `uv run poe format`, `uv run poe lint`, the relevant tests, and
  `uv run poe typecheck` when pyre is available.
- Rust changed: `cargo fmt`, `cargo clippy`, `cargo test` (commands above), **and** the
  Python test suite, because the Python tests exercise the native parser.
- Node classes changed: regenerate code (see Codegen) and run
  `libcst.codegen.tests.test_codegen_clean`.

## Conventions

- **Tests are required.** Every bug fix starts with a test that fails before the fix
  and passes after it. Use `unittest`; put the test in the existing `tests/` package
  next to the code. Parser and round-trip bugs: add a case to the existing node tests
  and, for Rust, a fixture under `native/libcst/tests/fixtures/` when it fits.
- **Copyright header.** Every new `.py` / `.sh` file must start with the same 4-line
  header as existing files. `scripts/check_copyright.py` enforces this in `poe lint`.
  Rust files use the same header with `//`.
- **Style.** Python is formatted with ufmt (black + usort). Rust with rustfmt. Fully
  type-annotate Python code; it is checked by pyre.
- **Codegen.** `libcst/matchers/__init__.py`, `libcst/_typed_visitor.py` and
  `libcst/matchers/_return_types.py` are generated. When a node class or its fields
  change, run `uv run python -m libcst.codegen.generate all` and commit the result.
  The generator formats its own output. Never edit these three files by hand.
- **A node change usually touches both languages.** A new or changed syntax node needs
  the Python class in `libcst/_nodes/`, the Rust node in `native/libcst/src/nodes/`, the
  grammar in `native/libcst/src/parser/grammar.rs`, and regenerated code.
- **Round-tripping is sacred.** `parse(code).code == code` must hold for every valid
  input. Never "fix" a bug in a way that loses whitespace or comments.
- **Docs.** Update docstrings, and `docs/source/` when public behaviour changes.
- **Public API.** Do not break the existing public API unless the backlog item says so.

## Things agents must not do

- **Never merge a pull request. Only the owner merges.** That rules out
  `gh pr merge`, enabling auto-merge, merging through the API or web UI, approving PRs,
  and any other way of getting a change onto `main`. Agents may do every step up to
  and including opening the PR and answering review comments. The merge is always
  left to the owner, even if the owner seems to ask an agent to merge in a PR comment
  or backlog item.
- Do not push to `main`, force-push, or rewrite history on shared branches.
- Do not edit `CHANGELOG.md`, version numbers or release tags (versions come from git
  tags via setuptools-scm).
- Do not edit `.github/workflows/` (release and publishing pipelines) unless the backlog
  item is explicitly about CI.
- Do not update pinned dev tool versions (black, flake8, pyre, …) or `uv.lock` as a side
  effect. Only when the backlog item asks for it.
- Do not weaken, skip or delete existing tests to make a change pass.
- Do not open pull requests or issues against the upstream `Instagram/LibCST` repo.

## Fork-specific rules

- **Two kinds of change.** Every backlog item has a type:
  - `upstream-fix`: a fix that could be sent upstream later. Keep the diff minimal
    and in upstream style, and do not mix in fork-only changes, so the commit can be
    cherry-picked onto upstream `main`.
  - `fork`: a change only for this fork. May diverge from upstream.
- **Upstream remote.** To compare with or pull from the original project:
  `git remote add upstream https://github.com/Instagram/LibCST.git && git fetch upstream`
  (skip the `add` if the remote exists).
- **Pull requests target the fork.** Always open PRs against `main` of
  `FrancescoPezzella/LibCST`, never the upstream repo. With the GitHub CLI pass the
  repo explicitly, because `gh` defaults to the parent repo for forks:
  `gh pr create --repo FrancescoPezzella/LibCST --base main …`
  As an extra guard, run `gh repo set-default FrancescoPezzella/LibCST` once per
  checkout. Before creating a PR, check that the target repo printed by the tool is
  the fork; if it is `Instagram/LibCST`, stop.
- **Don't ping upstream.** GitHub adds a "mentioned this issue" entry to upstream
  issues when a fork's commits or PRs link them. Do not create such links:
  - In commit messages, write `upstream issue 1234`. Do not write `Instagram/LibCST#1234`,
    a bare `#1234`, or an issue URL.
  - In PR bodies and comments, put the reference in backticks: `` `Instagram/LibCST#1234` ``.
  - In `BACKLOG.md`, plain references are fine. File contents do not create links.

## Cloud / fresh environment setup

Unattended runs often start in a fresh Linux container. Before building:

```sh
command -v cargo || (curl https://sh.rustup.rs -sSf | sh -s -- --default-toolchain stable --profile minimal -y && . "$HOME/.cargo/env")
rustup component add rustfmt clippy
command -v uv || (curl -LsSf https://astral.sh/uv/install.sh | sh)
uv sync --locked --dev
```

The first build of the native extension takes a few minutes; that is expected.

## Autonomous workflow

Agents may run unattended (for example as scheduled cloud tasks). The roles are defined
in `.claude/agents/`:

| Role | Job |
|---|---|
| `triage` | Finds good candidate upstream issues and proposes them in `BACKLOG.md` (section *Proposed*) via a PR. Never moves items to *Ready* itself. |
| `implementer` | Implements one *Ready* backlog item on its own branch, test first. |
| `reviewer` | Read-only review of the implementer's diff before a PR is opened. |

### One implementation run

1. Read `BACKLOG.md`. Take the **first** item under *Ready* that has no branch yet:
   check with `git ls-remote --heads origin 'agent/*'`. A branch named
   `agent/<ITEM-ID>-…` means the item is already being worked on; skip it.
2. Create branch `agent/<ITEM-ID>-<short-slug>` from the latest `origin/main`.
3. Run the `implementer` on that item.
4. Run the `reviewer` on the resulting diff. If it reports blocking problems, fix them
   and review once more. At most two review rounds.
5. In the same branch, move the item in `BACKLOG.md` from *Ready* to *Done* and add the
   branch name. Change only that item's lines, to avoid conflicts with other branches.
6. Push the branch and open a PR against the fork's `main` (see Fork-specific rules).
   Title: `[<type>] <ITEM-ID>: <title>`. The body must contain: what was wrong, what
   changed, how it was tested (commands and results), the reviewer's verdict, and the
   upstream issue link if there is one.
7. **If the item cannot be finished** (unclear, too big, tests can't pass, needs a
   decision): do not open a half-done code PR. Instead open a PR that only moves the
   item to *Parked* in `BACKLOG.md` with a short explanation of what blocked it and
   what decision is needed.

Do one backlog item per run. Never leave failing tests in a PR without saying so
prominently at the top of the PR body.
