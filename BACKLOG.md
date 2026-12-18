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
- Upstream: Instagram/LibCST#1234
- Depends on: B-000, … (optional: items that must be under *Done* on `main` first)
- Context: what is wrong or wanted, with a minimal reproduction if possible.
- Acceptance: testable criteria, e.g. "parse_module(<code>) round-trips; new test in X".
- Notes: optional (confidence, hints, constraints).
```

Next free ID: **B-096**

## Ready

<!-- The bugs below were all reproduced on libcst 1.9.0 (= upstream main apart from CI
     changes) with CPython 3.14 on 2026-12-11, unless the item says otherwise. -->

### B-016 · `parse_module(b"#\x80")` raises `SyntaxError` from encoding detection
- Type: upstream-fix
- Upstream: Instagram/LibCST#1078
- Depends on: B-003
- Context: `compile(b"#\x80", …)` accepts the input; libcst calls
  `tokenize.detect_encoding` in `libcst/_parser/detect_config.py`, which raises
  `SyntaxError: invalid or missing encoding declaration`.
- Acceptance: behave like `compile()` for bytes input: invalid UTF-8 in a comment on the
  first two lines is handled the way CPython does. Check what CPython 3.14 does exactly
  and match it; raise `ParserSyntaxError` (not a bare `SyntaxError`) if it is invalid.
- Notes: Confidence medium.

### B-017 · `ImportFrom` with a trailing comma and no parentheses generates invalid code
- Type: upstream-fix
- Upstream: Instagram/LibCST#532
- Depends on: B-003
- Context: `ImportFrom(module=Name("foo"), names=(ImportAlias(Name("bar"), comma=Comma()), ImportAlias(Name("baz"), comma=Comma())))`
  is accepted and generates `from foo import bar,baz,`, which is a syntax error. An
  existing test in `libcst/_nodes/tests/test_import.py` even expects this output.
- Acceptance: constructing it raises `CSTValidationError` unless `lpar`/`rpar` are set;
  the existing test is changed to expect the error (this is a fix, not a weakened test).
- Notes: Confidence high. Upstream PR Instagram/LibCST#869 (other author, open, old).

### B-018 · Newline whitespace without parentheses is accepted in `AnnAssign` and `Comparison`
- Type: upstream-fix
- Upstream: Instagram/LibCST#488, Instagram/LibCST#911
- Depends on: B-003
- Context: Nodes built by hand with `ParenthesizedWhitespace` (which may contain a
  newline) where no parentheses surround them generate invalid code: `foo:Foo\n=bar`
  (#488) and `a\n== b` (#911). libcst raises `CSTValidationError` for comparable
  cases elsewhere.
- Acceptance: the check must run where the enclosing parentheses are known, because a
  node is built before its parent:
  - `AnnAssign`: an annotated assignment is a statement and is never inside
    parentheses, so `AnnAssign` itself may raise `CSTValidationError` at construction
    when the whitespace around its `=` is a `ParenthesizedWhitespace`. A backslash
    continuation (`x: int \` newline `= 1`, stored as `SimpleWhitespace`) stays valid.
  - `Comparison`: the newline may be legal because of parentheses further out (the
    parser produces exactly this for `f(a\n == b)`), so the `Comparison` cannot check
    it on its own. Do the check where that context exists, for example while
    generating code (tracking whether the output is inside parentheses) or in the
    enclosing statement node. Choose one and explain the choice in the PR.
  - Parenthesized versions, `f(a\n == b)` and all other parser output still validate
    and round-trip. Tests for both nodes.
- Notes: Confidence medium. Do not add parentheses automatically (that is B-048). If the
  `Comparison` part has no clean place for the check, finish `AnnAssign`, and park the
  `Comparison` part with the options (B-019 has the same question).

### B-019 · Removing parentheses around a call chain generates invalid code
- Type: upstream-fix
- Upstream: Instagram/LibCST#531
- Depends on: B-018
- Context: `Call(func=Attribute(value=List([]), attr=Name("append"), dot=Dot(whitespace_before=ParenthesizedWhitespace(first_line=TrailingWhitespace(newline=Newline())))), args=[Arg(Integer("1"))])`
  generates `[]\n.append(1)`, which does not parse. A maintainer noted it is unclear
  which node should validate this, because the parentheses may belong to an outer node.
- Acceptance: code generation of such a tree raises `CSTValidationError` (or a clear
  error at `code_for_node` time) instead of producing invalid code; parsed code with
  the parentheses still round-trips.
- Notes: Confidence low-medium, because validation may need context from outer nodes.
  If there is no clean place for the check, park it with the options.

### B-020 · `StarredDictElement` accepts values that need parentheses
- Type: upstream-fix
- Upstream: Instagram/LibCST#519
- Depends on: B-003
- Context: `StarredDictElement(value=IfExp(...))` without parentheses generates
  `{**{"x": x} if x else {}}`, which is a syntax error. The same happens for
  `BooleanOperation`, `BinaryOperation` and other low-precedence expressions.
- Acceptance: `StarredDictElement` (and `StarredElement`, if it has the same gap) raises
  `CSTValidationError` for unparenthesized values that the grammar does not allow
  there; parenthesized values and parser output still validate. Tests.
- Notes: Confidence medium.

### B-021 · QualifiedNameProvider reports `builtins.None.join` for `".".join(...)`
- Type: upstream-fix
- Upstream: Instagram/LibCST#389
- Depends on: B-003
- Context: For `".".join(["a", "b"])` the `Call` and its `Attribute` get the qualified
  name `builtins.None`. `get_full_name_for_node` returns `None` for the string, and the
  scope code turns that into the name `None`.
- Acceptance: such calls (also on other literals: `b""`, `1 .real`, `[].append`) get
  no qualified name; `print(...)` still gets `builtins.print`. Tests in
  `libcst/metadata/tests/test_name_provider.py` (`QualifiedNameProviderTest`).
- Notes: Confidence high.

### B-022 · QualifiedNameProvider gives `f()(x)` the qualified name of `f`
- Type: upstream-fix
- Upstream: Instagram/LibCST#437, Instagram/LibCST#960
- Depends on: B-003
- Context: In `from example import decorator\ndecorator()(lambda x: x)\n`, the outer
  call (calling the *return value* of `decorator()`) also gets `example.decorator`.
  Codemods that match on the qualified name then change the wrong call.
- Acceptance: the outer call gets no qualified name (the return value has none); the
  inner call keeps `example.decorator`. Tests.
- Notes: Confidence medium: check how `Call` nodes get their names and whether other
  users depend on the current behaviour (codemods in `libcst/codemod/commands/`).

### B-023 · QualifiedNameProvider gives no name for keyword arguments
- Type: upstream-fix
- Upstream: Instagram/LibCST#520
- Depends on: B-024
- Context: For `def fun(arg): pass` + `fun(arg=1)`, the parameter has the qualified name
  `fun.<locals>.arg`, but the keyword `arg` in the call has none. A maintainer called
  this a bug.
- Acceptance: when the called function is defined in the module and resolvable, the
  keyword `Name` gets the parameter's qualified name; otherwise none. Tests.
- Notes: Confidence medium. Depends on B-024, which also touches how keyword names are
  treated by metadata.

### B-024 · ExpressionContextProvider marks keyword argument names as `LOAD`
- Type: upstream-fix
- Upstream: Instagram/LibCST#1217
- Depends on: B-003
- Context: In `fn(kwarg=1)` the keyword `Name("kwarg")` gets `ExpressionContext.LOAD`.
  `ast` gives keyword names no context, and libcst's own docs say it follows `ast` here
  (it does not assign context to `Attribute.attr` either).
- Acceptance: keyword names have no expression context; `fn` and the value keep theirs.
  Tests in `libcst/metadata/tests/test_expression_context_provider.py`.
- Notes: Confidence high. Upstream PR Instagram/LibCST#1478 (other author, open).

### B-025 · PositionProvider ranges of decorated definitions leave out the decorators
- Type: upstream-fix
- Upstream: Instagram/LibCST#972, Instagram/LibCST#1380
- Depends on: B-003
- Context: For `@decorator\ndef function(): ...` the `FunctionDef` range starts on the
  `def` line, although the decorators are child nodes. The same for `ClassDef`, and
  as a result an `IndentedBlock` that starts with a decorated function starts after
  the decorators (#1380). A maintainer agreed the range should include decorators.
- Acceptance: `FunctionDef` and `ClassDef` ranges start at the first decorator; the
  `IndentedBlock` test from #1380 passes. Update docs if they describe the old range.
- Notes: Confidence medium. This changes metadata that users may rely on: mention it
  clearly in the PR. The issue comments also mention `Tuple` ranges without their
  parentheses; leave that out unless it is the same fix.

### B-026 · Running a bare `CSTTransformer` breaks metadata dependencies of later subclasses
- Type: upstream-fix
- Upstream: Instagram/LibCST#1459
- Depends on: B-003
- Context: `MetadataDependent.get_inherited_dependencies` caches on the class with an
  attribute lookup that walks the MRO. After a metadata pass with a bare
  `CSTTransformer`, every subclass that has not cached yet inherits an empty set and
  raises `KeyError: 'PositionProvider is not declared as a dependency …'`.
- Acceptance: the reproduction in the issue works; the cache is per class (for example
  read via `cls.__dict__`). Test.
- Notes: Confidence high. Upstream PR Instagram/LibCST#1468 (other author, open).

### B-027 · `BatchableMetadataProvider` ignores `visit_*` methods assigned as aliases
- Type: upstream-fix
- Upstream: Instagram/LibCST#407
- Depends on: B-003
- Context: `visit_SimpleStatementLine = _visit_simple_block` in a
  `BatchableMetadataProvider` subclass is never called; a normal `def visit_…` is.
  Reproduced: 0 calls instead of 1.
- Acceptance: aliased visit/leave methods are called, like on a plain `CSTVisitor`.
  Find how the batched visitor collects methods (probably by the function's
  `__name__`). Tests.
- Notes: Confidence medium-high.

### B-028 · FullyQualifiedNameProvider raises `ValueError` for paths relative to the repo root
- Type: upstream-fix
- Upstream: Instagram/LibCST#722, Instagram/LibCST#1367
- Depends on: B-003
- Context: `FullRepoManager` takes paths relative to `repo_root_dir`, but
  `FullyQualifiedNameProvider.gen_cache` passes them to
  `calculate_module_and_package`, which calls `relative_to` on them again and raises
  `ValueError: … is not in the subpath of …` (traceback in #722).
- Acceptance: reproduce first with `FullRepoManager` and a relative and an absolute
  repo root. A simple `calculate_module_and_package(".", "a/b.py")` works, so the
  failure needs the exact path combination from the issues. Then fix it and add tests.
- Notes: Confidence medium. Upstream PR Instagram/LibCST#1483 (other author, open). If
  it cannot be reproduced, park it with what was tried.

### B-029 · `TypeInferenceProvider.gen_cache` fails with "Argument list too long"
- Type: upstream-fix
- Upstream: Instagram/LibCST#332
- Depends on: B-003
- Context: `gen_cache` passes all paths to one `pyre query` command line, which exceeds
  `ARG_MAX` on large repos. A maintainer preferred batching inside the provider.
- Acceptance: paths are sent in batches of a reasonable size and the results merged;
  a test that mocks the subprocess call checks the batching and the merged result.
- Notes: Confidence medium. No real pyre needed for the test.

### B-030 · `ApplyTypeAnnotationsVisitor` stops annotating after a repeated assignment
- Type: upstream-fix
- Upstream: Instagram/LibCST#1479
- Depends on: B-003
- Context: With stub `A: int\n\ndef f(x: int) -> int: ...` and source
  `A = 1\nA = 2\n\ndef f(x):\n    return x\n`, `f` is left unannotated. In
  `_annotate_single_target` the target name stays on `self.qualifier` in one branch.
  Reproduced on 1.9.0.
- Acceptance: the example from the issue gives the expected output, also in a class
  body and with `overwrite_existing_annotations=True`. Tests.
- Notes: Confidence high. Upstream PR Instagram/LibCST#1480 (other author, open).

### B-031 · `ApplyTypeAnnotationsVisitor` ignores `overwrite_existing_annotations` for attributes
- Type: upstream-fix
- Upstream: Instagram/LibCST#1159
- Depends on: B-030
- Context: Stub `class X:\n    x: int\n` applied to `class X:\n    x: str\n` with
  `overwrite_existing_annotations=True` leaves `x: str`. Also for `x: str = "a"` and
  module-level globals.
- Acceptance: with the flag the annotation becomes `int`; without it, it stays `str`.
  Tests.
- Notes: Confidence high. Depends on B-030 (same file). Upstream PR
  Instagram/LibCST#1467 (other author, open).

### B-032 · `libcst.tool codemod -u` produces a diff that `patch` cannot apply
- Type: upstream-fix
- Upstream: Instagram/LibCST#788
- Depends on: B-003
- Context: The unified diff from `-u` fails with `patch` ("Hunk #1 FAILED") on short
  files, while `diff -u` of the same change applies. The issue compares both outputs
  and has a file to reproduce with the built-in `AddTrailingCommas` codemod.
- Acceptance: reproduce, then make the diff identical in form to `diff -u` (hunk
  headers, context lines, missing newline at end of file); a test applies the generated
  diff with `difflib`/`patch` semantics and gets the transformed file.
- Notes: Confidence medium-low: find the exact difference first.

### B-033 · Ctrl+C does not stop a parallel codemod
- Type: upstream-fix
- Upstream: Instagram/LibCST#849
- Depends on: B-003
- Context: With `parallel_exec_transform_with_prettyprint` (used by
  `libcst.tool codemod`), SIGINT only interrupts the current worker; the run continues.
  `TransformExit` is treated as a skip.
- Acceptance: one Ctrl+C stops the whole run, terminates the workers and exits with a
  non-zero status and a short message. A test sends SIGINT (or raises
  `KeyboardInterrupt` in a worker) and checks that no further files are processed.
- Notes: Confidence low-medium: signal handling with multiprocessing differs per
  platform. Linux behaviour is required; do not break Windows.

### B-034 · `test_codemod_formatter_error_input` fails with newer Black
- Type: upstream-fix
- Upstream: Instagram/LibCST#1220, Instagram/LibCST#1423
- Depends on: B-003
- Context: The test feeds deliberately invalid code to Black and checks Black's exact
  error message. Black 24.10 changed the message, and Black 25.9 no longer fails on the
  input at all. With the currently pinned `black==25.1.0` it passes, so this only breaks
  when Black is updated.
- Acceptance: the test checks that the formatter error is reported, without depending on
  Black's wording or version (for example a fake formatter command that always fails).
  It passes with whatever formatter the test uses after B-003.
- Notes: Confidence medium. B-003 may already have changed this test; if so, check
  whether anything is left and close the item in its PR. Upstream PR
  Instagram/LibCST#1440 (other author, open) only updates the input.

### B-035 · Inverted matchers (`~m.Name(...)`) crash in `@visit`/`@leave` decorators
- Type: upstream-fix
- Upstream: Instagram/LibCST#544, Instagram/LibCST#1115
- Depends on: B-003
- Context: `@m.visit(~m.Name("c"))` raises
  `AttributeError: module 'libcst' has no attribute '_InverseOf'` when the visitor is
  created: `_get_possible_match_classes` in `libcst/matchers/_visitors.py` looks up the
  matcher's class name in `libcst`.
- Acceptance: an inverted matcher in a decorator works and is called for every node
  that does not match (its possible classes are all node classes); also for
  `~(m.Name() | m.Integer())`. Tests.
- Notes: Confidence high.

### B-036 · Pickling an inverted matcher hits `RecursionError`
- Type: upstream-fix
- Upstream: Instagram/LibCST#907
- Depends on: B-003
- Context: `pickle.loads(pickle.dumps(~m.Name("x")))` recurses forever:
  `_InverseOf.__getattr__` (and `_ExtractMatchingNode.__getattr__`) in
  `libcst/matchers/_matcher_base.py` reads `self._matcher` before it exists during
  unpickling. Parallel codemods pickle matchers, so this breaks them.
- Acceptance: both classes survive a pickle round trip and still match the same nodes.
  Tests.
- Notes: Confidence high.

### B-037 · A `FlattenSentinel` return annotation on a `@leave` function raises `TypeError`
- Type: upstream-fix
- Upstream: Instagram/LibCST#1075
- Depends on: B-003
- Context: `@m.leave(m.FunctionDef())` on a method annotated
  `-> cst.FlattenSentinel[cst.FunctionDef]` raises `TypeError: issubclass() arg 1 must
  be a class` when the visitor is created; unparametrized `FlattenSentinel` raises
  `MatchDecoratorMismatch`. The runtime signature check does not handle these.
- Acceptance: `FlattenSentinel`, `FlattenSentinel[X]` and unions containing them are
  accepted where a `leave_*` may return them. Tests.
- Notes: Confidence high. Upstream PR Instagram/LibCST#1465 (other author, open).

### B-038 · Matcher visitors crash on classes whose `dir()` lists inaccessible names
- Type: upstream-fix
- Upstream: Instagram/LibCST#1458
- Depends on: B-003
- Context: After importing Twisted, `AddImportsVisitor(CodemodContext(), …)` raises
  `AttributeError: __provides__`: `_gather_constructed_visit_funcs` iterates `dir(obj)`
  and calls `getattr` on each name, and zope.interface lists `__provides__` without
  making it accessible.
- Acceptance: names that raise `AttributeError` are skipped (or only names that look like
  visit/leave functions are inspected). Test with a small class whose `__dir__` returns
  an inaccessible name; do not add Twisted as a dependency.
- Notes: Confidence medium-high. Upstream PR Instagram/LibCST#1460 (other author, open).

### B-039 · `deep_replace` type annotations are too narrow
- Type: upstream-fix
- Upstream: Instagram/LibCST#906, Instagram/LibCST#965
- Depends on: B-003
- Context: `node.deep_replace(arg, new_arg)` on a `Call` is a type error ("expected
  Call"), and passing `RemovalSentinel.REMOVE` or a `FlattenSentinel` is rejected,
  although the transformer behind it accepts them.
- Acceptance: the second argument accepts any `CSTNode`, `RemovalSentinel` or
  `FlattenSentinel`, with a return type that is still as precise as possible. A pyre
  typecheck test (or a small file checked by `poe typecheck`) covers both cases.
- Notes: Confidence medium.

### B-040 · `CSTTransformer.on_leave` return annotation is too strict
- Type: upstream-fix
- Upstream: Instagram/LibCST#441
- Depends on: B-039
- Context: `on_leave` in `libcst/_visitors.py` is annotated to return the same type as
  `original_node`, but a transformer may return a different node type (for example a
  `Name` for a `Float`).
- Acceptance: the annotation allows any `CSTNode`, `RemovalSentinel` or
  `FlattenSentinel`; pyre still passes on the whole code base. Test as in B-039.
- Notes: Confidence medium. Depends on B-039 (related annotations in `_nodes/base.py`).

### B-041 · `get_metadata` returns `X | type[_UNDEFINED_DEFAULT]` for pyright
- Type: upstream-fix
- Upstream: Instagram/LibCST#1107
- Depends on: B-003
- Context: pyright infers `CodeRange | type[_UNDEFINED_DEFAULT]` for
  `self.get_metadata(PositionProvider, node)`; mypy infers `CodeRange`. Users need
  casts or ignores.
- Acceptance: `get_metadata` (on `MetadataDependent` and wherever it is defined) gets
  `@overload`s: without a default it returns the provider's type, with a default it
  returns the union of both. pyre passes; if pyright can be run via `uvx`, check the
  issue's example with it and mention the result in the PR.
- Notes: Confidence medium.

### B-043 · `AsName.name` type annotation is too narrow
- Type: upstream-fix
- Upstream: Instagram/LibCST#503
- Depends on: B-003
- Context: In `with x as a[1]:` the `AsName.name` is a `Subscript`, but it is annotated
  as `Name | List | Tuple`. In `with` items any assignment target is allowed; in
  imports and `except` only a `Name`.
- Acceptance: the annotation accepts every target the parser produces
  (`BaseAssignTargetExpression`), without breaking the public API; codegen regenerated.
  Splitting `AsName` into separate classes is out of scope (that needs a design
  decision).
- Notes: Confidence medium. Upstream PR Instagram/LibCST#1494 (other author, open).

### B-044 · Wrong type hint for `self.stack` in the tutorial
- Type: upstream-fix
- Upstream: Instagram/LibCST#1285
- Depends on: B-003
- Context: `docs/source/tutorial.ipynb` annotates `self.stack` as
  `List[Tuple[str, ...]]` in `TypingCollector` and `TypingTransformer`, but it only
  ever holds `str` (`self.stack.append(node.name.value)`).
- Acceptance: both annotations are `List[str]`; `uv run --group docs poe docs` builds
  without new warnings. This changes example code in the docs, not libcst's own type
  hints.
- Notes: Confidence high. Upstream PR Instagram/LibCST#1503 (other author, open).

### B-045 · `RecursionError` on long implicit string concatenations
- Type: upstream-fix
- Upstream: Instagram/LibCST#409, Instagram/LibCST#1178
- Depends on: B-003
- Context: `x = (\n"a"\n"a"\n … )` with 400 parts parses, but visiting it with a
  `CSTTransformer` raises `RecursionError`; with 1500 parts `parse_module` plus
  `.code` raises `RecursionError` (parsing or code generation, not narrowed down), and
  with 3000 parts the process dies. `ConcatenatedString` is a
  nested binary tree, so its depth grows with the number of parts. (The related
  Instagram/LibCST#980, `pydoc_data/topics.py`, now parses fine; it is in B-088.)
- Acceptance: 3000 parts parse, round-trip, visit with a transformer, and work with
  `MetadataWrapper` without raising the recursion limit globally. Options: visit and
  generate code for chains of `ConcatenatedString` iteratively, or flatten them.
  Flattening changes the public node structure; only do that if the iterative approach
  fails, and explain it in the PR.
- Notes: Confidence low-medium.

### B-046 · Native parser stack overflow on a huge nested expression
- Type: upstream-fix
- Upstream: Instagram/LibCST#1000
- Depends on: B-003
- Context: A real file from PyPI with a gigantic expression (attached to #1000:
  https://github.com/Instagram/LibCST/files/12445264/huge.txt) overflows the native
  parser's stack and kills the process; CPython also refuses it with a
  `RecursionError`. The related Instagram/LibCST#619 now parses fine (B-088).
- Acceptance: parsing that file raises a Python exception (`ParserSyntaxError` or
  `RecursionError`) instead of crashing the process; normal code is not slowed down
  measurably. Test with a generated input of the same shape, not the downloaded file.
- Notes: Confidence low. `grammar.rs` has best-effort recursion depth checks; more of
  them may be enough. Upstream PR Instagram/LibCST#1491 (other author, open).

### B-047 · Free-threaded build crashes on musllinux during a parallel codemod
- Type: upstream-fix
- Upstream: Instagram/LibCST#1362
- Depends on: B-003
- Context: Running `RemoveUnusedImportsCommand` over `libcst/_nodes/` with CPython
  3.13t on musllinux crashes with SIGSEGV within seconds (docker reproduction in the
  issue). The comments point to a CPython issue (python/cpython#131338) and musl
  limitations.
- Acceptance: reproduce in the musllinux container, find whether the crash is in
  libcst (native extension) or in CPython, and fix it if it is in libcst.
- Notes: Confidence low. This probably cannot run in a normal agent environment (needs
  docker). If it cannot be reproduced, park it right away with that reason.

### B-092 · Use builtin generics in type hints (`List[...]` → `list[...]`)
- Type: fork
- Upstream: none
- Depends on: B-003
- Context: B-002 modernized the type hints but left `typing.List`, `Dict`, `Set`,
  `Tuple`, `Type` and `FrozenSet` alone, because the owner's typing rule forbade that
  rewrite. The owner has since allowed it, in a PR of its own. Two rewrites are still
  forbidden: `TypeVar` self types → `Self`, and PEP 695 syntax (`def f[T](...)`,
  `class C[T]`, `type X = …`). This replaces the typing rule in B-002 and B-003.
- Acceptance:
  - The PR only changes type hints, the `typing` imports they used, the Ruff config
    below and regenerated code. No other cleanup, and no change in behaviour.
  - Ruff's `UP006` is applied to `libcst` and `scripts` in its own commit. Then remove
    the `typing` imports that are no longer used (`F401`); check every removal in an
    `__init__.py`, which may be a re-export.
  - `UP006` and `UP035` are removed from `ignore` in `[tool.ruff.lint]`, so new code
    follows the same style. `UP008`, `UP040`, `UP046`, `UP047` and `UP049` stay ignored.
    Update the comment there that explains the typing rule.
  - The diff contains neither forbidden rewrite: no `Self`, and no PEP 695 syntax. Say
    in the PR how that was checked.
  - Tests that use `typing.List` and similar on purpose keep doing so, with a
    per-file ignore or `noqa`. For example, `libcst/tests/test_type_enforce.py` tests
    the `typing` forms, which users of libcst may still write.
  - Codegen reads the node classes' annotations: update the generator if needed,
    regenerate, and commit the result. `test_codegen_clean` passes.
  - The public API does not change. Full test suite, lint and typecheck pass.
- Notes: Confidence medium-high. A trial run on the B-003 branch changed 584 places in
  94 files, all with Ruff's automatic fix; the tests were not run. Watch for classes
  with a field called `type`: in `libcst/_nodes/tests/base.py` the result is
  `type: type[cst.CSTNode]`, which a type checker may reject.

### B-095 · GatherExportsVisitor ignores `__all__.remove()`
- Type: upstream-fix
- Upstream: Instagram/LibCST#1481
- Depends on: B-006
- Context: B-006 made `GatherExportsVisitor` handle `__all__.append()` and
  `.extend()`, but deliberately ignores `__all__.remove()`. The visitor only adds
  names, so `RemoveUnusedImportsCommand` can never lose an import because of it. In
  `__all__ = ["a", "b"]` + `__all__.remove("a")`, `"a"` is still reported as exported,
  which only makes the codemod keep an import it could remove. Low priority.
- Acceptance:
  - `__all__ = ["a", "b"]` + `__all__.remove("a")` at module level → `{"b"}`.
  - A name is only removed when it is certain that no occurrence remains at runtime.
    The export must be kept in all of these cases (found in the review of PR #31 on
    the fork): the removal is inside an `if`/`try`/loop, a function or class body, or
    an expression; the name occurs more than once (`["a", "a"]`, or `append` after the
    assignment); the name is added in code that may run more than once (a loop, a
    comprehension, a lambda); the name is added in a place the visitor does not
    traverse (`x = __all__.append("a")`); or a count is unknown
    (`__all__.extend(["a"] * 2)`, starred or other dynamic elements).
  - Tests in `libcst/codemod/visitors/tests/test_gather_exports.py` for each case
    above, plus one in `libcst/codemod/commands/tests/test_remove_unused_imports.py`.
- Notes: Confidence medium. Low priority. Exact counting is open-ended; the safest
  design is probably to allow `remove` only when every addition to `__all__` in the
  module is a plain literal in a module-level statement, and to ignore it otherwise.
  The fork's PR #31 (commits fea05b2 and dfadb52) has a partial attempt with tests.

## Proposed

### B-007 · Replace libcst's own `@add_slots` with `dataclass(slots=True)`
- Type: fork
- Upstream: none
- Depends on: B-002
- Context: The CST node classes already have `__slots__`: 203 classes, mostly nodes in
  `libcst/_nodes/` and some others such as the parser partials, use
  `@add_slots` from `libcst/_add_slots.py`, a copy of an old backport of the
  dataclasses module. Since Python 3.10 the standard library does the same with
  `@dataclass(slots=True)`.
  Switching removes that copied code, including its pickling workaround for frozen
  slotted dataclasses, and may fix the zero-argument `super()` problem behind B-009,
  if the CPython versions the fork supports update the `__class__` cell for
  `slots=True` (check this; do not assume it). Memory use and attribute access should
  not change, because the nodes already have slots. The generated matcher classes in
  `libcst/matchers/__init__.py` (174 frozen dataclasses) have no slots; adding them
  there would be a codegen change and may save memory when many matchers exist.
- Acceptance:
  - `@add_slots` is replaced by `slots=True` on every class that uses it, and
    `libcst/_add_slots.py` is removed (keep a re-export only if something outside
    `libcst/` imports it). Nothing else in the classes changes: no field, annotation or
    signature.
  - Behaviour stays the same: pickling, `deepcopy`, `deep_equals`, `with_changes`,
    subclassing a node, the full test suite, `poe lint` (including `slotscheck`),
    codegen-clean and typecheck pass.
  - A reproducible benchmark (a script under `scripts/`, not part of the test suite)
    that parses, visits and transforms a few large files, run before and after, with
    time and peak memory in the PR body. It must not be measurably slower.
  - Matchers: only add slots there if the benchmark shows a clear gain, and say so in
    the PR.
- Notes: Confidence medium. Proposed by Claude when the owner asked for changes that
  make the code faster; a speed gain is not expected, the gain is less custom code.
  The owner decides whether it goes to *Ready*. If pyre does not understand
  `slots=True`, park the item with the errors.

### B-042 · The parser accepts `f = *2`, which CPython rejects
- Type: upstream-fix
- Upstream: Instagram/LibCST#501
- Depends on: B-003
- Context: The issue reported that `Assign.value` can be a `StarredElement`, which was
  not a `BaseExpression` then. That part is fixed: `StarredElement` is now a
  `BaseExpression` (checked on libcst 1.9.0). What is left: `f = *2` parses into
  `Assign(value=StarredElement(...))`, while CPython rejects it ("can't use starred
  expression here"). `f = *a, b` is a valid `Tuple`.
- Acceptance: the parser rejects `f = *2` like CPython does; `f = *a, b`,
  `f = (*a, b)` and `f = [*a]` still parse and round-trip. Native fixture and test.
- Notes: Confidence medium-low. Low priority: libcst accepting a little invalid code
  does not break round-tripping. Moved out of *Ready* during review, because the
  reported bug no longer exists; the owner may also move it to *Rejected*.

<!-- Feature requests and other changes from upstream issues, added 2026-12-11. Each
     needs the owner's decision; most also need a design decision before an agent can
     do them, so their Acceptance is a starting point. All would come after B-003. -->

### B-048 · Add parentheses automatically when generating code for nested expressions
- Type: upstream-fix
- Upstream: Instagram/LibCST#341
- Context: Replacing `x` in `x * y` with `1 + 2` generates `1 + 2 * y`. libcst never adds
  parentheses by itself; users must do it. The issue asks for code generation (or a
  helper) that adds them only where precedence requires.
- Acceptance: needs a decision first: automatic in codegen (behaviour change) or an
  opt-in helper/transformer such as `libcst.helpers.ensure_parenthesized`. Then:
  `parse_module(tree.code)` is equivalent to `tree` for the cases in the issue.
- Notes: Upstream PR Instagram/LibCST#458 (old, open). Related to B-018–B-020.

### B-049 · `@leave` matchers match the original node, not the updated one
- Type: upstream-fix
- Upstream: Instagram/LibCST#399, Instagram/LibCST#888
- Context: A `@m.leave(matcher)` function is called when the *original* node matches,
  even if earlier leave functions changed it so that the updated node no longer matches
  (or the other way round). This surprised users and caused wrong output in shed.
- Acceptance: needs a decision: document the behaviour clearly, or add an opt-in to
  match on the updated node. Changing the default would break existing codemods.

### B-050 · Better module-header comment handling
- Type: upstream-fix
- Upstream: Instagram/LibCST#405
- Context: A comment above the first statement of a module goes to `Module.header`, not
  to the statement's `leading_lines`, unlike inside a function. The maintainers
  suggested treating only `#!` and PEP 263 encoding comments (first two lines) as the
  header.
- Acceptance: needs a decision; it changes how existing code is parsed. Round-trip must
  stay exact.

### B-051 · `.code` property on statements and expressions
- Type: upstream-fix
- Upstream: Instagram/LibCST#408
- Context: Getting code for a node needs `Module([]).code_for_node(node)`. A maintainer
  agreed to a `.code` property on expressions and statements, with documented limits
  (default indent and newline).
- Acceptance: `.code` on `BaseExpression`, `BaseSmallStatement`, `BaseCompoundStatement`
  equals `Module([]).code_for_node(node)`; documented; tests.

### B-052 · Replace many nodes at once (`deep_replace` for several nodes)
- Type: upstream-fix
- Upstream: Instagram/LibCST#277
- Context: After one `deep_replace` all node identities change, so metadata such as
  scopes no longer applies and a second `deep_replace` fails to find its node. A
  batched variant would replace a mapping of old → new nodes in one pass.
- Acceptance: e.g. `CSTNode.deep_replace_many(mapping)`; tests; docs.

### B-053 · Matchers: shallow `replace` that only looks at the given node
- Type: upstream-fix
- Upstream: Instagram/LibCST#339
- Context: `m.replace` always walks the whole tree; there is no version that only
  checks the node itself, like `extract` vs `extractall`.
- Acceptance: needs a naming decision (the existing `replace` cannot be renamed).

### B-054 · Error-tolerant parsing
- Type: upstream-fix
- Upstream: Instagram/LibCST#310
- Context: Parse code with syntax errors and keep the valid parts, as IDE parsers do.
- Acceptance: large design question for the native parser. Probably too big for this
  fork; propose rejecting unless the owner needs it.

### B-055 · `SuperClassProvider` metadata
- Type: upstream-fix
- Upstream: Instagram/LibCST#273
- Context: Provide the superclasses of each class via Pyre, like `TypeInferenceProvider`.
  Needs a Pyre query that does not exist yet.
- Acceptance: blocked on Pyre; propose rejecting.

### B-056 · Instance attributes (`self.x = …`) in scope metadata
- Type: upstream-fix
- Upstream: Instagram/LibCST#328
- Context: `ScopeProvider` ignores `self.bar = 1` in methods, so instance attributes do
  not appear in the class scope. A maintainer said it is deliberately left out to keep
  the analysis simple, but that the `self` case could be special-cased.
- Acceptance: needs a decision on how to represent them (class scope assignments may
  confuse existing users).

### B-057 · `ApplyTypeAnnotationsVisitor`: add class attributes that only exist in the stub
- Type: upstream-fix
- Upstream: Instagram/LibCST#323
- Context: A stub attribute `name: str` in a class is not added to the source class
  when the source has no assignment to it.
- Acceptance: such attributes are inserted at the top of the class body (with an option
  to turn it off); tests.

### B-058 · Port the retype test cases to `ApplyTypeAnnotationsVisitor`
- Type: upstream-fix
- Upstream: Instagram/LibCST#316
- Context: retype's test suite covers many annotation cases; porting it would improve
  coverage of a visitor that MonkeyType depends on.
- Acceptance: relevant cases ported (check retype's licence, MIT); failures become new
  bug items.

### B-059 · Codemod configuration: config file location and `pyproject.toml`
- Type: upstream-fix
- Upstream: Instagram/LibCST#317, Instagram/LibCST#850
- Context: `libcst.tool codemod` only reads `.libcst.codemod.yaml` from the current
  directory. Requests: a CLI option for its location (#317, a maintainer agreed) and
  support for `[tool.libcst.codemod]` in `pyproject.toml` (#850).
- Acceptance: `--config PATH`; `pyproject.toml` is read when no YAML file exists
  (`tomllib`, after B-002); precedence documented; tests.

### B-060 · Register codemods through package entry points
- Type: upstream-fix
- Upstream: Instagram/LibCST#434
- Context: Libraries such as Hypothesis want to ship codemods that `libcst.tool` finds
  without each user editing `modules:` in the config.
- Acceptance: modules from an entry point group (e.g. `libcst.codemods`) are searched in
  addition to the configured ones (`importlib.metadata`); tests; docs.

### B-061 · Type inference without Pyre (Jedi, mypy, LSP)
- Type: upstream-fix
- Upstream: Instagram/LibCST#451, Instagram/LibCST#947
- Context: `TypeInferenceProvider` only works with Pyre. Requests for Jedi (#451) and for
  other type checkers via LSP (#947; a pyright maintainer advised against LSP for this).
- Acceptance: needs a decision on which backend. Upstream PR Instagram/LibCST#1488
  (other author, open) adds an optional Jedi provider.

### B-062 · Codemod: `Optional`/`Union` → PEP 604 `|`
- Type: upstream-fix
- Upstream: Instagram/LibCST#535
- Context: A built-in codemod that rewrites `typing.Union[...]` and `typing.Optional[...]`
  to `X | Y`, adding `from __future__ import annotations` where needed.
- Acceptance: codemod command with tests, including string annotations and aliases of
  `typing`.

### B-063 · Codemod: `x = x + y` → `x += y`
- Type: upstream-fix
- Upstream: Instagram/LibCST#541
- Context: A maintainer was open to a codemod that turns such assignments into augmented
  assignments.
- Acceptance: only for simple names and safe operators (not for mutable types where
  `+=` differs, unless documented); tests.
- Notes: Upstream PR Instagram/LibCST#1502 (other author, open).

### B-064 · Codemod: remove quotes from string annotations
- Type: upstream-fix
- Upstream: Instagram/LibCST#982
- Context: Turn `def foo() -> "A":` into `-> A` and add `from __future__ import
  annotations` where needed.
- Acceptance: codemod command; leaves strings that cannot be parsed or are needed at
  runtime alone; tests.

### B-065 · `AddImportsVisitor`: add imports inside `if TYPE_CHECKING:`
- Type: upstream-fix
- Upstream: Instagram/LibCST#1052
- Context: When adding imports only needed for annotations, they should go into an
  `if TYPE_CHECKING:` block (creating it and importing `TYPE_CHECKING` if needed).
- Acceptance: opt-in parameter; tests for an existing and a missing block.

### B-066 · Better parser error messages
- Type: upstream-fix
- Upstream: Instagram/LibCST#645, Instagram/LibCST#1028
- Context: `parse_expression`/`parse_statement` give generic errors when given a
  statement or several statements (#645). `def f(*):` reports "expected one of ,, NAME"
  at the wrong place, where CPython says "named arguments must follow bare *" (#1028).
  The maintainers said the parser generator makes good messages hard.
- Acceptance: needs a decision on scope; start with the two concrete cases.

### B-067 · Test the native parser's error messages
- Type: upstream-fix
- Upstream: Instagram/LibCST#1179
- Context: `libcst/_parser/tests/test_parse_errors.py` only checks that the native parser
  raises, not the message or position, so regressions such as B-012/B-013 are not
  caught.
- Acceptance: the test checks native messages and positions; done after B-012 and B-013.

### B-068 · Limit the native parser to a given Python version
- Type: upstream-fix
- Upstream: Instagram/LibCST#740
- Context: `PartialParserConfig(python_version=…)` does not restrict the native parser, so
  code parsed "as 3.8" may contain newer syntax.
- Acceptance: needs a design decision (see also upstream discussion in #776).

### B-069 · Expression context of names in import statements
- Type: upstream-fix
- Upstream: Instagram/LibCST#761
- Context: `ExpressionContextProvider` gives `LOAD` to the names in `import a`, although
  the import binds (stores) `a`. A maintainer agreed with `STORE` for the bound names
  but did not decide on the rest.
- Acceptance: needs a decision on each position (table in the issue); behaviour change.

### B-070 · Documentation of common pitfalls
- Type: upstream-fix
- Upstream: Instagram/LibCST#798, Instagram/LibCST#882, Instagram/LibCST#1444
- Context: Three things users found out the hard way: `MatchIfTrue` with a lambda fails
  in parallel codemods because lambdas cannot be pickled (#798); metadata must be
  looked up with `original_node`, not `updated_node` (#882); `updated_node` is a new
  object even when nothing changed (#1444).
- Acceptance: a section in `docs/source/best_practices.rst` covering all three, with
  workarounds.

### B-071 · Documentation additions
- Type: upstream-fix
- Upstream: Instagram/LibCST#77, Instagram/LibCST#1188, Instagram/LibCST#450
- Context: A page on the differences between libcst and `ast` (#77, the issue has a
  table); a link to the playground at https://libcst.me/ (#1188, maintainers agreed);
  tutorial notebooks show raw reStructuredText in mybinder (#450).
- Acceptance: #77 and #1188 are straightforward; #450 needs a decision (may not be worth
  it).

### B-072 · Matcher decorators in metadata providers
- Type: upstream-fix
- Upstream: Instagram/LibCST#800
- Context: Allow `@m.visit`/`@m.leave` in metadata providers, e.g. a
  `MatcherDecoratableMetadataProvider` (sketch in the issue).
- Acceptance: new base class with tests and docs.

### B-073 · Allow `EmptyLine` in a `FlattenSentinel` returned from `leave_*`
- Type: upstream-fix
- Upstream: Instagram/LibCST#803
- Context: Replacing an `if` with its body loses the comment in the `if`'s
  `leading_lines`, because a `FlattenSentinel` may only contain statements.
- Acceptance: needs a design decision (e.g. move leading lines onto the first new
  statement in a helper instead of changing the sentinel type).

### B-074 · `IfExp` field order differs from source order
- Type: upstream-fix
- Upstream: Instagram/LibCST#875
- Context: `IfExp` has fields `test, body, orelse`, but the source order is
  `body if test else orelse`; visit order and printing differ, which confuses users.
- Acceptance: changing the field order breaks positional construction (public API).
  Propose rejecting unless done in a backwards-compatible way.
- Notes: Upstream PR Instagram/LibCST#1441 (other author, open) reorders the fields.

### B-075 · Helper to evaluate literal containers
- Type: upstream-fix
- Upstream: Instagram/LibCST#878
- Context: `Integer.evaluated_value` exists, but not for tuples, lists, dicts. A
  maintainer preferred a helper in `libcst.helpers` (like `ast.literal_eval`) with
  clear safety notes.
- Acceptance: `libcst.helpers.literal_eval(node)` for literal-only nodes; tests; docs.

### B-076 · `MatcherDecoratableTransformer` is over 3× slower than `CSTTransformer`
- Type: upstream-fix
- Upstream: Instagram/LibCST#880
- Context: Even without any decorators, subclassing `MatcherDecoratableTransformer`
  instead of `CSTTransformer` made a real test suite 3.6× slower.
- Acceptance: a benchmark (like B-007) and a fast path when no matcher decorators are
  used; numbers in the PR.

### B-077 · Matchers for qualified names without lambdas
- Type: upstream-fix
- Upstream: Instagram/LibCST#881
- Context: Matching a call whose qualified names include a given name needs
  `MatchMetadataIfTrue` with a lambda, which cannot be pickled (B-070, #798).
- Acceptance: a picklable matcher such as `m.MatchQualifiedName("unittest.mock.patch")`;
  tests.

### B-078 · `with_deep_changes` type annotation
- Type: upstream-fix
- Upstream: Instagram/LibCST#963
- Context: `with_deep_changes(old_node=node.args, …)` works but is a type error. A
  maintainer said it could not be typed correctly; `ParamSpec` was suggested.
- Acceptance: needs investigation; do after B-039.

### B-079 · `call_if_not_inside` with a matcher for the node itself
- Type: upstream-fix
- Upstream: Instagram/LibCST#1051
- Context: `@call_if_not_inside(m.FunctionDef())` on a `@leave(m.FunctionDef())` is
  never called, because a function counts as being inside itself.
- Acceptance: needs a decision: document it, or exclude the node itself.

### B-080 · Make `MaybeSentinel` a dataclass
- Type: upstream-fix
- Upstream: Instagram/LibCST#1122
- Context: Every node is a dataclass except `MaybeSentinel` (an `Enum`), which makes
  generic serialization harder.
- Acceptance: probably propose rejecting: it is an enum sentinel, and changing it may
  break `is MaybeSentinel.DEFAULT` checks.

### B-081 · pyright rejects matcher types in `|` annotations
- Type: upstream-fix
- Upstream: Instagram/LibCST#1143
- Context: Matcher classes override `__or__`, so `list[Name | int]` (matchers) is not a
  valid type expression for pyright. A maintainer saw no easy fix.
- Acceptance: needs a design decision.

### B-082 · Whitespace and comment ownership around removed elements
- Type: upstream-fix
- Upstream: Instagram/LibCST#1157, Instagram/LibCST#1377
- Context: Removing the last argument of a multi-line call leaves `foo(\n    )`, because
  the whitespace after `(` belongs to the call (#1157). A trailing comment after the last
  dict element belongs to the closing brace instead of the element (#1377).
- Acceptance: needs a design decision; probably helpers rather than a model change.

### B-083 · Validation of the space after `with`, like `if`/`while`/`assert`
- Type: upstream-fix
- Upstream: Instagram/LibCST#1224
- Context: `With` allows `withx()` as an intermediate state, the other keyword
  statements raise `CSTValidationError`.
- Acceptance: `With` validates the same way; check that the parser never produces such a
  node.

### B-084 · Base-class matchers (`m.BaseString`) match subclasses
- Type: upstream-fix
- Upstream: Instagram/LibCST#1366
- Context: `m.matches(cst.SimpleString("'foo'"), m.BaseString())` is `False`; the docs
  say base matchers exist only for typing.
- Acceptance: needs a decision; behaviour change for existing matchers.

### B-085 · Remove the pure-Python parser
- Type: fork
- Upstream: Instagram/LibCST#1370
- Context: The old parso-based parser has been scheduled for removal since 1.0.0
  (2023). Removing it shrinks the code base and fits the fork's modernization (B-001,
  B-002).
- Acceptance: `libcst/_parser/` keeps only what the native parser needs;
  `LIBCST_PARSER_TYPE=pure` gives a clear error; tests that only test the pure parser are
  removed with a note in the PR (this is a deliberate removal, not weakening tests).
- Notes: Upstream PR Instagram/LibCST#1442 (other author, open).

### B-086 · Narrow `Attribute.value` in import statements for type checkers
- Type: upstream-fix
- Upstream: Instagram/LibCST#1451
- Context: In `ImportFrom.module` and `ImportAlias.name` an `Attribute`'s value is
  always a `Name` or `Attribute`, but it is typed as `BaseExpression`. The issue
  proposes a type-checking-only `ImportAttribute`.
- Acceptance: needs a decision; check pyre support for the `TYPE_CHECKING` trick.

### B-087 · Replace `assertRaises(Exception)` in the tests
- Type: upstream-fix
- Upstream: Instagram/LibCST#457
- Context: Several tests use `with self.assertRaises(Exception):`, which also passes on
  unrelated errors.
- Acceptance: each use checks the specific exception (and message where useful).
- Notes: Upstream PR Instagram/LibCST#1501 (other author, open).

### B-093 · Publish the fork under its own package name
- Type: fork
- Upstream: none
- Context: The owner wants to publish the fork on PyPI one day, but **not yet**. The
  name `libcst` belongs to upstream on PyPI and Test PyPI, so the fork needs its own
  distribution name. `.github/workflows/pypi_upload.yml` still comes from upstream. It
  failed on every push to `main` at the Test PyPI upload with `invalid-publisher`,
  because the fork is not a trusted publisher there. It has been disabled in the GitHub
  Actions settings since 2026-12-13. When enabled, it uploads to Test PyPI on every push
  to `main`, and to the real PyPI when a GitHub release is published or the workflow is
  started by hand (`workflow_dispatch`, which accepts any commit).
- Acceptance:
  - `pyproject.toml` has the new distribution name, and `[project.urls]` and the install
    instructions in `README.rst` point to the fork. `uv.lock` is updated for the new name
    without other version bumps.
  - The import name stays `libcst`, unless the owner decides otherwise. The README says
    that the package cannot be installed next to upstream's `libcst`, because both
    install the same files.
  - The dev environment still tests the fork's code. `hypothesmith` depends on `libcst`,
    so after the rename it can install upstream's package over the fork's.
  - The built version is the intended one. setuptools-scm reads it from git tags, and the
    fork has no tags of its own yet.
  - A wheel and a source distribution build under the new name, and a local install of
    each in a clean environment can parse a file. The item ends here: nothing is uploaded
    before the PR is merged.
- Owner only, after the merge (agents must not enable or start `pypi_upload.yml`, or
  create tags or releases):
  1. Register the fork as a trusted publisher on PyPI and on Test PyPI (separate
     accounts; a "pending publisher" works before the project exists).
  2. Enable the workflow: `gh workflow enable pypi_upload.yml --repo
     FrancescoPezzella/LibCST`. The next push to `main` uploads to Test PyPI.
  3. Check that an install from Test PyPI can parse a file. Only then publish the first
     GitHub release, which uploads to PyPI.
- Notes: Do not move this to *Ready* before the owner has chosen the distribution name
  and the version scheme. This item explicitly allows changing `pypi_upload.yml`. Look at
  the packaging reports in B-090 again at that point.

<!-- Upstream issues that need no code change in this fork. Listed so that triage does not
     propose them again; the owner can move them to Rejected. -->

### B-088 · Upstream issues that no longer reproduce, or are not bugs
- Type: none (no code change)
- Upstream: Instagram/LibCST#219, Instagram/LibCST#439, Instagram/LibCST#446,
  Instagram/LibCST#449, Instagram/LibCST#498, Instagram/LibCST#530,
  Instagram/LibCST#619, Instagram/LibCST#727, Instagram/LibCST#901,
  Instagram/LibCST#924, Instagram/LibCST#980, Instagram/LibCST#1118,
  Instagram/LibCST#1183, Instagram/LibCST#1216, Instagram/LibCST#1271,
  Instagram/LibCST#1443, Instagram/LibCST#1446
- Context: Checked on libcst 1.9.0 with CPython 3.14 on 2026-12-11:
  - Documentation already fixed on main: #449 (`docs/source/metadata.rst` now uses
    `libcst.metadata.PositionProvider`) and #1446 (the front page, included from
    `README.rst`, now says "Python 3.0 -> 3.15").
  - Parse and round-trip fine now: #439 (`with f()as g:`), #446 (`\x0c` indent), #530
    (`from math import (nan\n as NaN)`), #619 (long `+` chain), #901 (`\r` line endings),
    #1216 (parenthesized `case`), #1271 (spaces around `/` and `*` parameters
    round-trip), #1443 (`except A, B, C:`), #980 (`pydoc_data/topics.py`).
  - #924: `RemoveImportsVisitor` no longer crashes on `Literal["r+"]`.
  - #727: likely fixed. The codemod CLI now passes a copy of the original `scratch`
    (`libcst/codemod/_cli.py`) instead of an empty dict; not verified by running
    `EnsureImportPresentCommand --module x`.
  - #1183: a commenter reports it was fixed on main.
  - #498: not a bug. Names bound in a class body are not visible inside a comprehension
    in that class, so `random` in `[random.lol for _ in ()]` does not refer to the class
    import, and in the second example `b()` refers to the class-level `b`.
  - #1118: not a bug; the commenters found it was user error (a node built without the
    required parentheses).
  - #219: `f"{a or ""}"` (same quotes inside an f-string) was invalid when the issue was
    filed, but is valid since Python 3.12 (PEP 701). Rejecting it only for older target
    versions is part of B-068.
- Acceptance: none. Suggest moving this item to *Rejected*.

### B-089 · Questions and support requests
- Type: none (no code change)
- Upstream: Instagram/LibCST#427, Instagram/LibCST#776, Instagram/LibCST#944,
  Instagram/LibCST#1009, Instagram/LibCST#1201, Instagram/LibCST#1286
- Context: How-to questions (#427 extracting properties into a superclass, #1009 calling
  `visit_<Node>_<attr>`, #1201 adding a statement to a class, #1286 `elif` handling),
  #944 (silencing "Failed to determine module name": set `repo_root` correctly), and
  #776 (a maintainer's discussion of supported Python versions, relevant to B-001/B-002
  but not a task).
- Acceptance: none. Suggest moving this item to *Rejected*; #1009 and #1201 could become
  documentation (see B-070) if the owner wants.

### B-090 · Packaging and distribution reports
- Type: none (no code change)
- Upstream: Instagram/LibCST#331, Instagram/LibCST#347, Instagram/LibCST#768,
  Instagram/LibCST#818, Instagram/LibCST#821, Instagram/LibCST#1175,
  Instagram/LibCST#1176, Instagram/LibCST#1248, Instagram/LibCST#1249
- Context: Reports from Linux distribution packagers and wheel users: tests failing when
  run from an installed package or sdist without test data (#331, #347, #818, #1176),
  docs build warnings in a downstream build (#821), `libcst.tests.pyre` missing from
  the package list (#1175), an offline build without the Rust crates (#1248), the crate
  missing test fixtures (#1249), and no Python 3.7 arm64 wheels (#768, obsolete).
- Acceptance: none, as long as the fork does not publish its own packages (the repo
  still contains upstream's `pypi_upload.yml`). Suggest *Rejected*; #1175 and #1249 are
  small packaging fixes if the owner starts publishing.

### B-094 · `GatherNamesFromStringAnnotationsVisitor` skips interpolations of concatenated f-strings and t-strings
- Type: upstream-fix
- Upstream: none
- Depends on: B-004
- Context: `visit_ConcatenatedString` in
  `libcst/codemod/visitors/_gather_string_annotation_names.py` always returns `False`.
  When `evaluated_value` is `None` (an f-string or, after B-004, a t-string is part of
  the concatenation), `handle_any_string` does nothing and the children are not
  visited either, so names in the interpolations are missed. A single f-string is
  visited normally. Reproduction on `main`, with `from typing import TypeVar`:
  `x: f"{TypeVar('T', bound='Foo')}"` gathers `{'Foo', 'T'}`, but
  `x: f"{TypeVar('T', bound='Foo')}" f""` gathers nothing. Found by the Proofline
  review bot on the B-004 PR (#27) for concatenated t-strings.
- Acceptance:
  - Concatenated f-strings and t-strings in annotations gather the same names as the
    single string does (`{'Foo', 'T'}` in the example above).
  - Plain concatenated strings (`"A" "B"`) behave as before: parsed as one string
    annotation, not visited twice.
  - Tests in `libcst/codemod/visitors/tests/test_gather_string_annotation_names.py`
    for f-strings and t-strings.
- Notes: Confidence medium-high. Likely fix: return `True` from
  `visit_ConcatenatedString` when `node.evaluated_value is None`. Check that
  `ScopeProvider._handle_string_annotation` does not have the same gap. Very rare in
  real code; low priority. The t-string tests need B-004 on `main`.

## Done

### B-014 · Valid code rejected when a keyword touches a float or a parenthesis
- Type: upstream-fix
- Upstream: Instagram/LibCST#950, Instagram/LibCST#952
- Depends on: B-009
- Context: CPython accepts these, libcst raises `CSTValidationError` ("Must have at
  least one space …"): `_ in.0`, `while.0:_`, `_ if _ else.0`, `(_ if _ else _)in _`,
  `_ if(_ if _ else _) else _`, `_ if _ else(_ if _ else _)`, `def _(): return(_ if _ else _)`.
  The `_safe_to_use_with_word_operator` checks are too strict for a following `.0`
  float and for parenthesized expressions.
- Acceptance: all seven inputs parse and round-trip; inputs that really need a space
  (`_ if _ elsex`) still fail. Tests in the node tests for each node involved.
- Notes: Confidence medium. Depends on B-009, which fixes the `lambda` cases of #952 in
  the same code.
- Branch: agent/B-014-keyword-touching-float-paren

### B-013 · Unmatched closing bracket is reported at 1:0
- Type: upstream-fix
- Upstream: Instagram/LibCST#1112
- Depends on: B-003, B-012
- Context: A stray `]` on line 3 gives `tokenizer error: unmatched ']'` at line 1,
  column 0. The tokenizer error falls back to `(0, 0)` in `errors.rs`, although the
  position is known.
- Acceptance: the error points at the stray bracket (also for `)` and `}`); tests.
- Notes: Confidence medium-high. Depends on B-012 because both change `errors.rs`.
  Upstream PR Instagram/LibCST#1499 (other author, open).
- Branch: agent/B-013-unmatched-closing-bracket

### B-012 · `ParserSyntaxError.raw_line` is off by one
- Type: upstream-fix
- Upstream: Instagram/LibCST#1472
- Depends on: B-003
- Context: For `x = (1 2)\ny = 3\nz = 4\n` the error says `raw_line=2, raw_column=8`;
  it should be line 1, column 9. The native error adds 1 to an already 1-based line
  (`native/libcst/src/parser/errors.rs`), which also breaks the tab adjustment and the
  end-of-file clamping in `libcst/_exceptions.py`. The issue has a full analysis.
- Acceptance: both examples from the issue report the right line and column; tests for
  an error on the first line, a middle line and the last line, and with tabs.
- Notes: Confidence high. Upstream PR Instagram/LibCST#1474 (other author, open).
- Branch: agent/B-012-parser-raw-line

### B-011 · Native parser ignores `PartialParserConfig(default_newline=…)`
- Type: upstream-fix
- Upstream: Instagram/LibCST#902
- Depends on: B-003
- Context: `parse_module("x = 1\r\n", PartialParserConfig(default_newline="\n")).default_newline`
  is `"\r\n"`; it should be `"\n"` (the old pure-Python parser respected it).
- Acceptance: the configured value wins; without a configured value the detected newline
  is used as before. Test in `libcst/_parser/tests/`.
- Notes: Confidence high. Upstream PR Instagram/LibCST#1504 (other author, open).
- Branch: agent/B-011-default-newline-config

### B-010 · `(n): int = 1` fails to parse
- Type: upstream-fix
- Upstream: Instagram/LibCST#1011
- Depends on: B-003
- Context: A parenthesized simple target in an annotated assignment is valid Python, but
  the native parser raises `ParserSyntaxError`.
- Acceptance: `(n): int = 1`, `((n)): int = 1` and `(a.b): int = 1` parse and round-trip;
  invalid targets such as `(a, b): int = 1` still fail. Grammar change in `grammar.rs`,
  native fixture, node test.
- Notes: Confidence high. Upstream PR Instagram/LibCST#1486 (other author, open).
- Branch: agent/B-010-parenthesized-annassign-target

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
  - `__all__.remove()` is ignored (owner's decision on PR #31): exact counting turned
    out to be open-ended, and a wrong count makes `RemoveUnusedImportsCommand` delete
    a needed import. Proper support is B-095.
  - Dynamic arguments such as `__all__.extend(sub.__all__)` are ignored, as are calls on
    other names (`other.append("x")`).
  - `RemoveUnusedImportsCommand` keeps the import in the example above.
  - Tests in `libcst/codemod/visitors/tests/test_gather_exports.py` and
    `libcst/codemod/commands/tests/test_remove_unused_imports.py`.
- Notes: Confidence high. The issue's first comment has a suggested patch. Upstream
  PR Instagram/LibCST#1482 (by another author, open) handles `append`/`extend` only and
  deliberately leaves out `.remove()`; so does this item in the end (see B-095).
- Branch: agent/B-006-gather-exports-list-methods

### B-009 · `TypeError` from `super()` in `Lambda` when a keyword is followed by `(lambda …)`
- Type: upstream-fix
- Upstream: Instagram/LibCST#1061, Instagram/LibCST#1448, Instagram/LibCST#952 (part)
- Depends on: B-003
- Context: `parse_module("() if 0 else(lambda:())")` raises
  `TypeError: super(type, obj): obj (instance of Lambda) is not an instance or subtype of type (Lambda)`.
  Also `_ if _ else(lambda:_)` and `def _(): return(lambda:_)` (from #952).
  `Lambda._safe_to_use_with_word_operator` calls zero-argument `super()`, which breaks
  because `@add_slots` rebuilds the class. #1448 (`from __future__ import (...)` then
  `__metaclass__ = type`) shows the same traceback; it did not reproduce on 3.14, but
  check it on the other supported versions.
- Acceptance: the three inputs parse and round-trip; no zero-argument `super()` is left
  in any `@add_slots` class in `libcst/_nodes/` (grep), with a test that would catch a
  new one if practical.
- Notes: Confidence high. A closed upstream PR (Instagram/LibCST#1475) tried the same fix.
- Branch: agent/B-009-lambda-super-slots

### B-008 · Whitespace before `:` is dropped in `except` handlers without `as`
- Type: upstream-fix
- Upstream: Instagram/LibCST#1457
- Depends on: B-003
- Context: Round-trip failure. `parse_module("try: pass\nexcept A :\n pass\n").code`
  returns `"try: pass\nexcept A:\n pass\n"`; the same for `except* A :`. With `as e :`
  the space is kept.
- Acceptance: both inputs round-trip exactly; tests in `libcst/_nodes/tests/test_try.py`
  and a native fixture.
- Notes: Confidence high. Upstream PR Instagram/LibCST#1473 (other author, open).
- Branch: agent/B-008-except-whitespace-before-colon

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
- Branch: agent/B-005-generic-func-scope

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
- Branch: agent/B-004-tstring-concat

### B-091 · Measure libcst's Python code with CodSpeed
- Type: fork
- Upstream: none
- Context: `.github/workflows/codspeed.yml` only runs the Rust parser benchmarks
  (`cargo codspeed run` in `native/`). Visitors, transformers, matchers, metadata and
  the conversion of the Rust tree to Python objects are not measured, so CodSpeed
  reports "no change" for every PR that only touches Python code, such as B-002.
  `pytest-codspeed` adds Python benchmarks to the same CodSpeed report.
- Acceptance:
  - Benchmarks in `scripts/benchmarks/` for at least: `parse_module`, an empty visitor, a
    transformer that changes every `Name`, `Module.code`, `matchers.findall`, and
    resolving `ScopeProvider` and `PositionProvider`. `poe test` does not run them.
  - The benchmarks are not in the built wheels (check one). They may be in the source
    distribution: setuptools-scm puts every tracked file there, including the rest of
    `scripts/`.
  - The input is a fixed file that is committed only for the benchmarks: a frozen copy
    of a large libcst module (for example `libcst/_nodes/expression.py`), with its
    copyright header. Do not read the live module or the Rust fixtures: those change,
    and then the results of two commits cannot be compared. Exclude the copy
    from Ruff with `extend-exclude` in `[tool.ruff]`.
  - `uv run poe lint` and `uv run poe typecheck` still pass. Pyre checks the whole
    repository in strict mode, so it will also see the benchmarks, their `pytest`
    import and the frozen copy.
  - `codspeed.yml` gets a second job for the Python benchmarks. It must be in this same
    workflow: CodSpeed only combines results from one workflow into one report. The
    Rust job stays as it is.
  - The new job runs on one Python version, pinned to an exact minor version. CodSpeed
    does not support running the same benchmark several times in a matrix. Install
    Python with `actions/setup-python`, which CodSpeed's docs call critical for
    tracing, and make sure uv uses that interpreter.
  - The native extension is built in release mode in that job. Check this; do not
    assume it: an editable install may give a debug build.
  - `pytest-codspeed` goes into its own dependency group, not into `dev`, and `uv.lock`
    is updated for it without other version bumps. The test suite stays on `unittest`.
  - A poe task runs the benchmarks locally, and `AGENTS.md` lists it under "Setup and
    commands".
  - The PR shows a CodSpeed run that contains both the Rust and the Python benchmarks.
- Notes: Confidence medium-high. High priority: the owner wants this done before the
  other items. This item explicitly allows changing
  `.github/workflows/codspeed.yml`, `pyproject.toml` and `uv.lock`. Doing it before
  B-007 gives that item a baseline on `main`; B-007 also asks for peak memory, which
  these benchmarks do not measure. It cannot show the gain from Python 3.10 to 3.11,
  because `main` requires 3.11 since B-002. A later change of the job's Python version
  (for example 3.11 to 3.12) would show up as a change in the results, so do that in a
  separate PR. `pytest-codspeed` 5.1.0 lists support for Python 3.9 to 3.15.
- Branch: agent/B-091-codspeed-python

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
  - `uv run poe format` runs `ruff check --select I --fix` (import sorting only) and
    then `ruff format`;
    `uv run poe lint` runs `ruff check` and `ruff format --check` instead of `_flake8`
    and `_ufmt`. `_slotscheck` and `_check_copyright` stay: Ruff does not replace them.
  - `black` (unless it is kept for `test_codemod_cli.py`, see below), `flake8`,
    `ufmt`, `usort` and `fixit` are removed from the dev dependencies, `.flake8` is
    deleted, and `[tool.black]`/`[tool.ufmt]` are replaced by `[tool.ruff]` with
    `target-version = "py311"`.
  - The Ruff rule set covers at least what `.flake8` enforces today, plus `UP`
    (pyupgrade) and `I` (isort), so the code stays modern. List the deliberate
    differences from the old flake8 config in the PR body.
  - The owner's typing rule from B-002 applies here too: Ruff must never ask for, or
    make, the two forbidden rewrites (builtin generics and PEP 695 type parameters).
    Put `UP006`, `UP040`, `UP046`, `UP047` and `UP049` in `ignore`, with a comment
    that explains why, and also `UP008` (see B-002 for why) and `UP035`: it would keep
    asking to replace `typing.List`, `typing.Dict` and similar with builtin generics
    (B-002 already moved the other imports to `collections.abc`). Check with `ruff rule`
    that no other enabled rule asks for or makes one of those two rewrites. Do not enable `FA`:
    `from __future__ import annotations` changes how annotations are evaluated at
    runtime, which codegen relies on.
    The owner confirmed that `ruff format` may change the layout of lines with type
    hints or parameters (line breaks, indentation, trailing commas), but never their
    content.
  - **Owner's rule: keep LibCST's current formatting as close as possible.** Ruff must
    format like Black and usort do today, ideally identically, so that the switch
    changes as few lines as possible. Start from Ruff's Black-compatible defaults
    (line length 88, double quotes, magic trailing comma respected, no `preview`, no
    `docstring-code-format`), `extend-exclude` for `native/` and `stubs/` (as in
    `[tool.ufmt]`), and import sorting configured like usort (`known-first-party =
    ["libcst"]`, `case-sensitive = false`, `order-by-type = false`,
    `force-sort-within-sections = true`; usort sorts `import x` and `from x import y`
    together, case-insensitively). Then:
    - run the new `poe format` on the code as it is after B-002 and count the changed
      lines; tune the configuration until that number is as small as Ruff allows;
    - list every remaining kind of difference in the PR body, with one example each
      and why no Ruff setting avoids it;
    - never pick a Ruff option that makes the output differ more from Black.
  - Codegen formats its output with Ruff instead of ufmt (see
    `libcst/codegen/generate.py`), and `test_codegen_clean` passes.
  - Black is also used outside linting: it is the default codemod formatter written by
    `python -m libcst.tool initialize` (`"formatter": ["black", "-"]` in
    `libcst/tool.py`), and `libcst/codemod/tests/test_codemod_cli.py` runs it. Keep that
    default (changing it would change public behaviour) and keep `black` as a
    dependency of the test suite, or switch the test to `ruff format -` if that keeps
    testing the same thing. Say in the PR which one you chose.
  - This item explicitly allows changing: `pyproject.toml` (dev dependencies, poe
    tasks, tool config), deleting `.flake8`, `uv.lock`, the `lint` job in
    `.github/workflows/ci.yml`, and `AGENTS.md` (the commands table and the "Style"
    line under Conventions).
  - Put the bulk reformat in its own commit, separate from the config change, and add
    that commit's SHA to `.git-blame-ignore-revs` (create it if needed). That SHA only
    stays valid if the PR is merged with "Create a merge commit": say so at the top of
    the PR body. If the PR is squash- or rebase-merged anyway, the SHA must be replaced
    by the one on `main` afterwards; the owner can add a small item for that.
  - Full test suite, lint, codegen-clean and typecheck pass.
- Notes: Confidence medium. With a Black-compatible configuration the reformat diff
  should be small; if it is still too big for one run, park it with a proposal to split
  it into "lint" and "format". Because Ruff formats (almost) like Black, `upstream-fix`
  commits should still cherry-pick onto upstream with little or no reformatting.
- Branch: agent/B-003-ruff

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
  - **Owner's typing rule** (narrowed by the owner after B-001, which followed a stricter
    version). Only two type-hint rewrites are forbidden:
    - builtin generics: `List[...]` → `list[...]`, and likewise `Dict`, `Set`,
      `Tuple`, `Type`, `FrozenSet`, … (Ruff `UP006`);
    - PEP 695 type parameters: `T = TypeVar("T")` → `def f[T](...)`, `class C[T]`,
      `type X = …` (Ruff `UP040`, `UP046`, `UP047`, `UP049`).

    Everything else may be modernized, as long as it is mechanical and safe: for
    example `Optional[X]` → `X | None`, `Union[X, Y]` → `X | Y`, imports from
    `collections.abc` instead of `typing`, `typing_extensions` names that 3.11's
    `typing` has, and the typing fallbacks for old versions. Signatures keep their
    parameter names, order, defaults and `*`/`/` markers; only their annotations may
    change, within this rule.
  - Modernize to 3.11 with a tool run through `uvx`, in its own commit:
    `uvx ruff check --select UP --ignore UP006,UP008,UP040,UP046,UP047,UP049 --target-version py311 --fix libcst scripts`.
    `UP008` (`super(X, self)` → `super()`) stays ignored for a different reason: it
    breaks in classes rebuilt by `@add_slots` (see B-009). Check with `ruff rule <code>`
    that no other selected rule makes one of the two forbidden rewrites. Before the run,
    remove the `# noqa: UP036` comments that B-001 added in `libcst/_flatten_sentinel.py`
    and `libcst/codemod/_dummy_pool.py`: those typing branches may go now. Also remove
    the remaining `sys.version_info < (3, 11)` branches and fallbacks (for example
    `tomli` → `tomllib`), if there are any.
  - After the run, `UP035` still **reports** `typing.List`, `typing.Dict` and similar
    names as deprecated. It cannot fix them, and they fall under the forbidden
    builtin-generics rewrite: leave them exactly as they are. The run does leave
    imports that are no longer used (for example `Optional` and `Union` after the
    `X | None` rewrite): remove those (`uvx ruff check --select F401 --fix libcst scripts`,
    then check every removal in `__init__.py` files, which may be re-exports) and run
    `uv run poe format`.
  - Codegen reads the node classes' annotations. If the rewrite changes annotations in
    `libcst/_nodes/`, regenerate the code (`uv run python -m libcst.codegen.generate all`)
    and commit the result. If the generator cannot handle a rewritten annotation, or
    its output would change the public API, keep the old annotation there and say so
    in the PR.
  - Say in the PR how you checked that the diff contains neither forbidden rewrite (for
    example by searching the added lines for `list[`, `dict[`, `set[`, `tuple[`,
    `type[` and for `def`/`class` names followed by `[`); the reviewer checks it too.
  - This item explicitly allows changing: `pyproject.toml` (`requires-python`, the
    3.10 classifier, `[tool.black] target-version` → `py311`, and `python_version`
    markers that become always true or always false, including the
    `typing-extensions; python_version < '3.10'` dependency, if no code needs it any
    more), the
    `.github/workflows/ci.yml` test matrix (remove `"3.10"`) and the `native` job's
    `"3.10"` entry (→ `"3.11"`), `.github/workflows/pypi_upload.yml` (its `"3.10"` pin,
    → the newest version that works, as in B-001), `uv.lock` and `[tool.cibuildwheel]`.
  - The public API does not change. Full test suite, lint, codegen-clean and typecheck
    pass.
- Notes: Confidence medium-high. Other code changes beyond the version bump are separate
  items (for example B-007).
- Branch: agent/B-002-drop-py310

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
  - **Owner's rule: no changes to type hints or parameters.** Every annotation stays
    exactly as it is (`Optional[X]`, `Union[X, Y]`, `List[...]`, `Dict[...]`, quoted
    annotations, `TypeVar`s, …), every import from `typing`/`typing_extensions` stays,
    and so does every version branch or fallback that chooses where a typing name is
    imported from, including `typing` vs `collections.abc` (for example the
    `ParamSpec` import in `libcst/codemod/_dummy_pool.py` and the
    `Iterable`/`Sequence` import in `libcst/_flatten_sentinel.py`). No
    function or method signature changes: parameter names, order, defaults, `*`/`/`
    markers and annotations stay as they are. If a change touches a type hint or a
    parameter, leave the old version.
  - Within that rule, modernize the other Python code in `libcst/` and `scripts/` to
    3.10, mechanically, with a tool run through `uvx`. Do not add the tool to the dev
    dependencies; that is B-003. For example:
    `uvx ruff check --select UP --ignore UP006,UP007,UP008,UP013,UP014,UP035,UP037,UP040,UP045,UP046,UP047,UP049 --target-version py310 --fix libcst scripts`.
    The ignored rules rewrite annotations or typing imports, except UP008
    (`super(X, self)` → `super()`), which breaks in classes rebuilt by `@add_slots`
    (see B-009). Check with `ruff rule <code>` that no other selected rule touches
    annotations or signatures in the Ruff version used, and ignore it too if it does.
    UP036 (outdated version blocks) stays selected, because it removes the old
    version branches this item wants gone, but it would also remove the two typing
    branches named above (`if sys.version_info < (3, 9):` in `_flatten_sentinel.py`
    and `if sys.version_info >= (3, 10):` in `_dummy_pool.py`). Before the tool run,
    add `# noqa: UP036` to those two `if` lines so they stay as they are.
    This includes removing `sys.version_info` branches and `try/except ImportError`
    fallbacks for versions below 3.10 that are not about typing or imports of typing
    names, for example the `< (3, 9)` check in
    `ConvertTypeComments.__init__` (`libcst/codemod/commands/convert_type_comments.py`)
    and `skipIf` conditions for old versions in the tests. Removing such a skip only
    drops a condition that can no longer be true; it does not weaken the test. Leave
    the legacy parso tokenizer's `version_info` checks alone: they describe the code
    being parsed, not the interpreter.
  - The diff contains no changed annotation, `typing` import or `def`/`lambda`
    signature. Say in the PR how you checked this (for example by reviewing every
    changed line that contains `:`, `->` or `def`); the reviewer checks it too.
  - Generated files (`libcst/matchers/__init__.py`, `libcst/_typed_visitor.py`,
    `libcst/matchers/_return_types.py`) do not change; `test_codegen_clean` passes.
  - The public API does not change.
  - This item explicitly allows changing:
    - `pyproject.toml`: `requires-python`, the 3.9 classifier,
      `[tool.black] target-version` (→ `py310`). Leave the
      `typing-extensions; python_version < '3.10'` dependency alone: it belongs to the
      typing fallback that stays;
    - `.github/workflows/ci.yml`: remove `"3.9"` from the test matrix, and move the
      single-version jobs (`lint`, `typecheck`, `docs`, which pin `"3.10"`) to the newest
      Python version their tools work on: try `"3.15"`, fall back to `"3.14"`, and
      say in the PR which one each job got and why;
    - `uv.lock`, regenerated with `uv lock` after the `pyproject.toml` change;
    - `AGENTS.md`: the line saying CI builds the docs with Python 3.10.
  - Check the `skip` list in `[tool.cibuildwheel]`: cibuildwheel takes the versions to
    build from `requires-python`, so `cp39` entries there become obsolete.
  - Full test suite, lint, codegen-clean and typecheck (pyre, Linux) pass.
- Notes: Confidence medium-high: the code diff is small once type hints are excluded.
  Put the tool's automatic rewrite in its own commit, separate from the hand-written
  changes (config, CI), so the review can focus on the latter. No behaviour changes:
  no rewrites to `match` statements or other non-mechanical refactors.
- Branch: agent/B-001-drop-py39

## Parked

### B-015 · Mixed tabs/spaces and backslash-continued indentation fail to parse
- Type: upstream-fix
- Upstream: Instagram/LibCST#829, Instagram/LibCST#951
- Depends on: B-003
- Context: Valid code that the native tokenizer rejects with `ParserSyntaxError`:
  `def foo(x):\n\t with x:\n\t\t pass\n` (#829), `fr"\\\n"`, `if _:\n _\n\\\nif _:\\ _`,
  `if _:\n if _:\n\t _`, `def e():\n r\n\\\ndef r():\n p` (#951).
- Acceptance: each input that CPython 3.14 compiles parses and round-trips; inputs that
  CPython rejects (inconsistent tabs/spaces) still fail. Native fixtures and tests.
- Notes: Parked because relaxing the token iterator's raw-prefix check makes the sample
  parse, but its round-trip then changes the original indentation. Preserving the exact
  absolute indentation requires carrying additional parsed indentation state through the
  Python CST and codegen. Decide whether to extend that representation before resuming.

## Rejected

_(empty)_
