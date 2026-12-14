# Requirement Traceability Ledger (CM-VER-001, CM-DEL-005)

| Requirement ID | Implementation Location | Verification Method / Test |
| :--- | :--- | :--- |
| `CM-SCP-001..007` | `cminor/` (all modules), `cminorcc` | `tests/run_tests.py` (positive, negative, CLI), `tests/test_linux_e2e.sh` |
| `EXT-001..010` | Python 3 stdlib only; `llc`/`qbe` + `gcc` on `.s`/`.o` | `cminor/driver.py`, `tests/test_linux_e2e.sh` |
| `CM-LANG-001..006` | `cminor/lexer.py`, `cminor/parser.py`, `cminor/semantics.py` | `tests/run_tests.py` (`test_positive_cases`, `test_negative_cases`), `--capabilities` |
| `CM-LEX-001..007` | `cminor/lexer.py` | `b1_precedence.cm`, `hash_directive`, `digraph_directive`, `line_splice_*`, `non_ascii`, `hex_literal`, `overflow_literal` |
| `CM-SYN-001..005` | `cminor/parser.py`, `cminor/ast_nodes.py` | `dangling_else`, `bare_unbraced_decl`, `empty_param_list_def`, `--dump-ast` determinism |
| `CM-SEM-001..007` | `cminor/semantics.py` | `shadowing_for_block`, `redecl_same_scope`, `assign_non_lvalue`, `void_as_value`, `wrong_arg_count`, `--dump-symbols` |
| `CM-EXP-001..008` | `cminor/parser.py`, `cminor/semantics.py`, `cminor/ir.py` | `b1_precedence.cm`, `b3_loops_shortcircuit.cm`, `all_binops`, `chained_assign_paren_lval` |
| `CM-STM-001..006` | `cminor/parser.py`, `cminor/semantics.py`, `cminor/ir.py` | `b3_loops_shortcircuit.cm`, `b4_void_args.cm`, `while_break_continue`, `for_omitted`, `missing_final_return` |
| `CM-IR-001..004` | `cminor/ir.py` | `--dump-ir` determinism, distinct TAC format |
| `CM-CG-001..009` | `cminor/backend_llvm.py`, `cminor/backend_qbe.py`, `cminor/driver.py` | `--emit-backend-ir` (LLVM & QBE), `backend_error_preserves_s`, `tests/test_linux_e2e.sh` |
| `CM-CLI-001..005` | `cminor/driver.py`, `cminorcc` | `test_cli_and_determinism` (exit codes 0, 1, 2; mutually exclusive flags) |
| `CM-DIA-001..004` | `cminor/diagnostics.py` | `test_negative_cases` (all 14 diagnostic categories) |
| `CM-NFR-001..005` | `cminor/lexer.py`, `cminor/parser.py`, `cminor/driver.py` | `nesting_20`, `35_functions`, `70_locals`, `long_line_2048`, `large_input_32kb`, `test_robustness_100` (120 cases, 5s timeout) |
| `CM-VER-001..006` | `tests/run_tests.py`, `tests/test_linux_e2e.sh`, `docs/` | Full suite execution & `docs/RUN_EVIDENCE.md` |
| `CM-DEL-001..006` | `README.md`, `docs/*`, `Makefile` | Self-contained repo in `e:\CC project` |
