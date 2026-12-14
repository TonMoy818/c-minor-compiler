# C Minor Compiler — Developer Report (CM-DEL-003)

## 1. Pipeline Overview

`cminorcc` is structured as a modular 6-stage pipeline in `cminor/`:

1. **Lexical Analysis (`cminor/lexer.py`)**: Handwritten scanner producing `Token(kind, lexeme, span, int_value)`. Tracks 1-based line/column and `at_line_start` across ASCII whitespace and comments so `#` / `%:` at directive position emits `UNSUPPORTED_PREPROCESSING_DIRECTIVE` while `#` inside comments is ignored. Enforces longest-token matching, decimal-only `0..2147483647` literals, and C23 keyword rejection.
2. **Syntax Analysis & AST (`cminor/parser.py`, `cminor/ast_nodes.py`)**: Handwritten LL(k) recursive-descent parser implementing Appendix A EBNF. Preserves `ParenExpr` nodes and `SourceSpan`s on every AST node for deterministic `--dump-ast` output. Panic-mode synchronization (`_sync_toplevel`, `_sync_stmt`) reports independent errors without infinite loops or cascades.
3. **Semantic Analysis (`cminor/semantics.py`)**: Uses a lexical scope stack (`file` → `function` → `block` / `for`). Enforces declaration-before-use, unique declarations per scope, inner shadowing, prototype/definition compatibility, `int main(void)`, `0..6` parameters, lvalue checks (`ParenExpr` preserves lvalue identity), loop-only `break`/`continue`, return-type matching, and the final top-level `return <expr>;` rule.
4. **Student IR (`cminor/ir.py`)**: Three-Address Code (`IRModule` → `IRFunction` → `IRSlot` + `IRInstr`). Assigns a unique `IRSlot` per symbol ID (disambiguating shadowed locals). Preserves left-to-right operand/argument evaluation and RHS-before-store assignment semantics. Lowers `&&` and `||` with explicit `BR_COND` control flow into a temporary slot so the RHS is never evaluated when short-circuited.
5. **Backend IL Lowering (`cminor/backend_llvm.py`, `cminor/backend_qbe.py`)**:
   - **LLVM**: Emits `target triple = "x86_64-pc-linux-gnu"`, `alloca i32` slots, opaque `ptr` `load`/`store`, `icmp` + `zext i1 ... to i32` normalization, and tracks basic-block termination so unreachable instructions after `ret`/`br` never produce invalid LLVM IR.
   - **QBE**: Emits `export function w $main()`, `alloc4 4` slots, `loadw`/`storew`, signed word arithmetic/comparisons (`csltw`, etc.), and `jnz`/`jmp`/`ret` with block-termination tracking.
6. **Driver & Diagnostics (`cminor/driver.py`, `cminor/diagnostics.py`)**: Implements all CLI flags, safe `subprocess.run(..., shell=False)` backend invocation, and atomic `.s` replacement (`tempfile.mkstemp` + `os.replace`) so existing `.s` files survive backend or I/O failures.
