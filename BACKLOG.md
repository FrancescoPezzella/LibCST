# Backlog

Work queue for this fork. The workflow is described in `AGENTS.md`, "Autonomous
workflow".

- **Proposed**: candidates (often added by the triage agent). The owner reviews them.
- **Ready**: approved, in priority order. The implementer takes the **first** item
  that has no `agent/<ID>-…` branch yet and whose dependencies are done.
- **Done**, **Parked**, **Rejected**: history. Triage never re-proposes these.

Only the owner moves items into *Ready* or *Rejected*.

## Item format

```
### B-001 · <short title>
- Type: upstream-fix | fork
- Upstream: Instagram/LibCST#1234 (or "none")
- Depends on: B-000, … (optional: items that must be under *Done* on `main` first)
- Context: what is wrong or wanted, with a minimal reproduction if possible.
- Acceptance: testable criteria, e.g. "parse_module(<code>) round-trips; new test in X".
- Notes: optional (confidence, hints, constraints).
```

Next free ID: **B-008**

## Ready

### B-001 · Drop Python 3.9 and modernize the code to 3.10
- Type: fork
- Upstream: Instagram/LibCST#1484
- Context: The package still supports Python 3.9 (`requires-python = ">=3.9"`), which
  has been end-of-life since October 2025. Dropping it lets the code use 3.10 syntax and
  removes compatibility code. This is the first of two steps: B-002 drops 3.10.
- Acceptance:
  - The package requires Python 3.10 or newer **at runtime**. Parsing code written for
    older Python versions (the `python_version` parser config, the grammar for 3.0–3.9)
    must keep working: this item is only about the interpreter libcst runs on.
  - Modernize the Python code in `libcst/` and `scripts/` to 3.10, mechanically, with
    a tool run through `uvx` (for example
    `uvx ruff check --select UP,FA --target-version py310 --fix libcst scripts`, or
    `pyupgrade --py310-plus`). Do not add that tool to the dev dependencies; that
    is B-003. This includes at least:
    - `Optional[X]` / `Union[X, Y]` → `X | None` / `X | Y` (PEP 604);
    - removing `sys.version_info` branches and `try/except ImportError` fallbacks for
      versions below 3.10, for example in `libcst/_flatten_sentinel.py` and
      `libcst/codemod/_dummy_pool.py` (`typing_extensions.ParamSpec` →
      `typing.ParamSpec`);
    - imports of `Callable`, `Iterable`, … from `collections.abc` instead of `typing`
      where the tool does that.
    Leave the legacy parso tokenizer's `version_info` checks alone: they describe the
    code being parsed, not the interpreter.
  - **Codegen must keep working with `X | Y`.** `libcst/codegen/gather.py` checks
    `_get_origin(typeobj) is Union`, which is false for a `types.UnionType` on 3.10–3.13.
    Make codegen (and any other runtime code that inspects annotations; grep for
    `Union`, `__origin__` and `get_type_hints`) handle both forms, and make the
    generated files (`libcst/matchers/__init__.py`, `libcst/_typed_visitor.py`,
    `libcst/matchers/_return_types.py`) use the new syntax too. Regenerate with
    `uv run python -m libcst.codegen.generate all`; `test_codegen_clean` passes.
  - The public API does not change: the same names are importable, and the generated
    matcher signatures accept the same types.
  - This item explicitly allows changing:
    - `pyproject.toml`: `requires-python`, the 3.9 classifier, the
      `typing-extensions; python_version < '3.10'` dependency (remove it),
      `[tool.black] target-version` (→ `py310`);
    - `.github/workflows/ci.yml`: remove `"3.9"` from the test matrix, and move the
      single-version jobs (`lint`, `typecheck`, `docs`, which pin `"3.10"`) to the newest
      Python version their tools work on: try `"3.15"`, fall back to `"3.14"`, and
      say in the PR which one each job got and why;
    - `uv.lock`, regenerated with `uv lock` after the `pyproject.toml` change;
    - `AGENTS.md`: the line saying CI builds the docs with Python 3.10.
  - Check the `skip` list in `[tool.cibuildwheel]`: cibuildwheel takes the versions to
    build from `requires-python`, so `cp39` entries there become obsolete.
  - Full test suite, lint, codegen-clean and typecheck (pyre, Linux) pass. pyre must
    accept the PEP 604 syntax; if the pinned `pyre-check==0.9.18` does not, park the
    item with the errors instead of updating pyre.
- Notes: Confidence medium: the diff is large (about 4000 `Optional`/`Union` uses),
  but mechanical. Put the tool's automatic rewrite in its own commit, separate from
  the hand-written changes (codegen, config, CI), so the review can focus on the
  latter. No behaviour changes: no rewrites to `match` statements or other
  non-mechanical refactors.

### B-002 · Drop Python 3.10 and modernize the code to 3.11
- Type: fork
- Upstream: Instagram/LibCST#1484
- Depends on: B-001
- Context: Python 3.10 has been end-of-life since October 2026. After B-001, drop it
  too, and use what 3.11 offers. 3.11 is also where CPython itself became much faster
  (PEP 659), so the minimum version alone already speeds up libcst for every user.
- Acceptance:
  - The package requires Python 3.11 or newer at runtime. Parsing code written for
    older Python versions keeps working (see B-001).
  - Modernize to 3.11 with the same kind of tool run as B-001
    (`--target-version py311`, or `pyupgrade --py311-plus`). In addition, by hand
    where it fits without changing behaviour:
    - `typing.Self` instead of a `TypeVar` bound to the class, for methods that
      return their own type (for example `_CSTNodeSelfT` in `libcst/_nodes/base.py`),
      **only** where the public signature stays equivalent for pyre and for users;
    - remove the remaining `sys.version_info < (3, 11)` branches and fallbacks
      (`tomli` → `tomllib`, `typing_extensions` imports that are in `typing` since
      3.11), if there are any.
  - This item explicitly allows changing: `pyproject.toml` (`requires-python`, the
    3.10 classifier, `[tool.black] target-version` → `py311`, and any
    `python_version` markers that become always true or always false), the
    `.github/workflows/ci.yml` test matrix (remove `"3.10"`) and the `native` job's
    `"3.10"` entry (→ `"3.11"`), `.github/workflows/pypi_upload.yml` (its `"3.10"` pin,
    → the newest version that works, as in B-001), `uv.lock` and `[tool.cibuildwheel]`.
  - The public API does not change. Full test suite, lint, codegen-clean and typecheck
    pass.
- Notes: Confidence medium. If `typing.Self` turns out to change pyre's view of
  the public API (matchers, `with_changes`, `visit`), leave it out and say so in the
  PR. Performance changes beyond the version bump are a separate item (B-007).

### B-003 · Use Ruff instead of Flake8, Black and ufmt/usort
- Type: fork
- Upstream: Instagram/LibCST#1506
- Depends on: B-002
- Context: Linting uses flake8 (`.flake8`) and formatting uses ufmt (black + usort),
  pinned in `pyproject.toml` (`black==25.1.0`, `flake8==7.2.0`, `ufmt==2.8.0`,
  `usort==1.0.8.post1`) and run through the poe tasks `format`, `_flake8` and `_ufmt`.
  `fixit==2.1.0` is also pinned but not used anywhere. Ruff replaces all of them, is
  much faster, and is the current standard.
- Acceptance:
  - `uv run poe format` runs `ruff format` and `ruff check --fix` (import sorting);
    `uv run poe lint` runs `ruff check` and `ruff format --check` instead of `_flake8`
    and `_ufmt`. `_slotscheck` and `_check_copyright` stay: Ruff does not replace them.
  - `black`, `flake8`, `ufmt`, `usort` and `fixit` are removed from the dev
    dependencies, `.flake8` is deleted, and `[tool.black]`/`[tool.ufmt]` are
    replaced by `[tool.ruff]` with `target-version = "py311"`.
  - The Ruff rule set covers at least what `.flake8` enforces today, plus `UP`
    (pyupgrade) and `I` (isort), so the code stays modern. List the deliberate
    differences from the old flake8 config in the PR body.
  - Codegen formats its output with Ruff instead of ufmt (see
    `libcst/codegen/generate.py`), and `test_codegen_clean` passes.
  - This item explicitly allows changing: `pyproject.toml` (dev dependencies, poe
    tasks, tool config), deleting `.flake8`, `uv.lock`, the `lint` job in
    `.github/workflows/ci.yml`, and `AGENTS.md` (the commands table and the "Style"
    line under Conventions).
  - Put the bulk reformat in its own commit, separate from the config change, and add
    that commit's SHA to `.git-blame-ignore-revs` (create it if needed).
  - Full test suite, lint, codegen-clean and typecheck pass.
- Notes: Confidence low to medium, because of the size of the reformat diff. If it is
  too big for one run, park it with a proposal to split it into "lint" and "format".
  After this item, fork commits are formatted by Ruff, so `upstream-fix` commits will no
  longer cherry-pick cleanly onto upstream without a reformat.

### B-004 · Implicit concatenation of t-strings raises CSTLogicError
- Type: upstream-fix
- Upstream: Instagram/LibCST#1485
- Depends on: B-003
- Context: `cst.parse_module('x = t"a" t"b"\n')` raises `CSTLogicError("Logic error!")`,
  although it is valid Python 3.14 (PEP 750). `ConcatenatedString._validate` in
  `libcst/_nodes/expression.py` only accepts `ConcatenatedString`, `SimpleString` and
  `FormattedString` on the right side, so a `TemplatedString` always raises. PEP 750
  only allows t-strings next to other t-strings; CPython rejects every other mix with
  `SyntaxError: cannot mix t-string literals with string or bytes literals`. libcst
  raises `CSTLogicError` for `"a" t"b"`, `f"a" t"b"` and `b"a" t"b"`, and wrongly
  accepts `t"a" "b"` and `t"a" f"b"`.
- Acceptance:
  - `parse_module('x = t"a" t"b"\n')` parses and round-trips, also when the parts are on
    separate lines inside parentheses.
  - `"a" t"b"`, `f"a" t"b"`, `b"a" t"b"`, `t"a" "b"` and `t"a" f"b"` raise
    `ParserSyntaxError` or `CSTValidationError` (never `CSTLogicError`), like
    `"a" b"b"` does today.
  - Building the nodes directly (`ConcatenatedString(TemplatedString(...), TemplatedString(...))`)
    validates the same way.
  - Tests in `libcst/_nodes/tests/test_template_strings.py`, plus a native fixture
    under `native/libcst/tests/fixtures/` if the grammar changes.
  - If a node field type is widened: codegen regenerated and `test_codegen_clean` passes.
- Notes: Confidence high. Check whether the native parser (`grammar.rs`) also needs a
  change, since it currently accepts `t"a" "b"`. Upstream PR Instagram/LibCST#1493 (by
  another author, open) is a possible reference; it touches `expression.py`,
  `matchers/__init__.py`, the t-string tests and `super_strings.py`.

### B-005 · ScopeProvider puts decorators and defaults of a generic function in the type parameters' scope
- Type: upstream-fix
- Upstream: Instagram/LibCST#1505
- Depends on: B-003
- Context: Python evaluates the decorators and parameter defaults of a generic function
  (PEP 695) outside the scope of its type parameters; only the annotations see them.
  `ScopeProvider` puts them in the `AnnotationScope`. In
  `T = 1\n\n@decorator(T)\ndef f[T](x: T, y=T) -> T: ...\n`, the `T` in `@decorator(T)`
  and in `y=T` resolve to the type parameter instead of the module-level `T`
  (`f.__defaults__ == (1,)` at runtime). A rename based on these scopes changes
  behaviour. The issue has a full reproduction script.
- Acceptance:
  - In the example above, the `T` in the decorator and in the default are in the
    `GlobalScope` and bound by the module-level assignment.
  - `x: T` and `-> T` stay in the `AnnotationScope`, bound by the `TypeVar`.
  - A generic method's defaults resolve in the class scope.
  - A regression test for decorators of a generic class (`@dec(T) class C[T]: ...`),
    even if that case already works.
  - The default of a lambda inside a type alias (`type A[T] = lambda x=T: x`) keeps its
    current scope: there it really is evaluated in the annotation scope.
  - Tests in `libcst/metadata/tests/test_scope_provider.py`.
- Notes: Confidence high. Upstream PR Instagram/LibCST#1507 (by another author, open)
  is a possible reference: it visits decorators before entering the annotation scope
  (as `visit_ClassDef` already does) and visits defaults in the enclosing scope.

### B-006 · GatherExportsVisitor ignores `__all__.append()`, `.extend()` and `.remove()`
- Type: upstream-fix
- Upstream: Instagram/LibCST#1481
- Depends on: B-003
- Context: `GatherExportsVisitor` (`libcst/codemod/visitors/_gather_exports.py`) reads
  `__all__` assignments, annotated assignments and `+=`, but has no `visit_Call`, so
  the method calls that the typing spec lists as supported `__all__` idioms are
  ignored. As a result `RemoveUnusedImportsCommand` deletes an import that is only
  exported through `.append()`:
  `'from pkg.core import helper\n\n__all__ = []\n__all__.append("helper")\n'` loses
  its import.
- Acceptance:
  - `__all__ = []` + `__all__.append("a")` → `explicit_exported_objects == {"a"}`.
  - `__all__ = []` + `__all__.extend(["a"])` (and a tuple) → `{"a"}`.
  - `__all__ = ["a", "b"]` + `__all__.remove("a")` → `{"b"}`. (The issue body says
    `['a']`; that is a typo, corrected in the issue's first comment.)
  - Dynamic arguments such as `__all__.extend(sub.__all__)` are ignored, as are calls on
    other names (`other.append("x")`).
  - `RemoveUnusedImportsCommand` keeps the import in the example above.
  - Tests in `libcst/codemod/visitors/tests/test_gather_exports.py` and
    `libcst/codemod/commands/tests/test_remove_unused_imports.py`.
- Notes: Confidence high. The issue's first comment has a suggested patch. Upstream
  PR Instagram/LibCST#1482 (by another author, open) handles `append`/`extend` only and
  deliberately leaves out `.remove()`; this item includes `.remove()`.

## Proposed

### B-007 · Use `slots=True` on the node dataclasses, if a benchmark shows it helps
- Type: fork
- Upstream: none
- Depends on: B-002
- Context: The CST nodes are frozen dataclasses (about 400
  `@dataclass(frozen=True, …)` in `libcst/`). Since Python 3.10, `slots=True` gives
  them `__slots__`: less memory per node and faster attribute access. libcst creates
  many nodes for large files, so this may speed up parsing and codemods noticeably.
  It is not free: slotted classes have no `__dict__`, `slots=True` creates a new class
  (which matters for `super()` without arguments and for subclasses), and users may
  subclass nodes.
- Acceptance:
  - A reproducible benchmark (a script under `scripts/`, not part of the test suite)
    that parses, visits and transforms a few large real-world files, run before and
    after, with the numbers (time and peak memory) in the PR body.
  - Only if it is clearly faster or smaller (for example ≥ 10% on one of the two): add
    `slots=True` to the node dataclasses. The full test suite, `poe lint` (including
    `slotscheck`), codegen-clean and typecheck pass, and pickling, `deep_equals`,
    `with_changes` and `deepcopy` of nodes keep working.
  - If the gain is small, or it breaks the public API (for example subclassing a node
    without slots), park the item with the numbers.
- Notes: Confidence low to medium. Proposed by Claude when the owner asked for changes
  that make the code faster; the owner decides whether it goes to *Ready*.

## Done

_(empty)_

## Parked

_(empty)_

## Rejected

_(empty)_
