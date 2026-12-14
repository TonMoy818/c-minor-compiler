# C Minor Compiler (`cminorcc`)

A complete, self-contained compiler for the **C Minor** language (SRS Version 1.0), implemented in Python 3 with dual approved native backends (**LLVM `llc`** and **QBE `qbe`**) targeting **Linux x86-64 (System V AMD64 ABI, ELF)**.

## Features & Architecture

1. **Handwritten Lexer** (`cminor/lexer.py`): Longest-token matching, 1-based line/column tracking, LF/CRLF support, `//` and non-nested `/* ... */` comments, C23 keyword rejection, and controlled rejection of `#` / `%:` preprocessing directives and `\` line splicing.
2. **Handwritten Recursive-Descent Parser & AST** (`cminor/parser.py`, `cminor/ast_nodes.py`): Implements every production in Appendix A EBNF, retains source spans, preserves parenthesization in `--dump-ast`, and performs panic-mode recovery.
3. **Semantic Analyzer & Symbol Table** (`cminor/semantics.py`): File-level function table, forward prototypes, parameter/block/`for`-init lexical scopes with shadowing, declaration-before-use, lvalue/type checking, loop-only `break`/`continue`, `int main(void)` validation, and explicit top-level final `return` enforcement.
4. **Student Three-Address Code IR** (`cminor/ir.py`): Independent TAC IR with unique variable slots, left-to-right evaluation, explicit short-circuit `&&`/`||` control flow, and deterministic `--dump-ir`.
5. **Backend IL Lowering** (`cminor/backend_llvm.py`, `cminor/backend_qbe.py`): Lowers Student IR to textual LLVM IR (`.ll`) or QBE IL (`.ssa`) and invokes `llc` or `qbe` to produce GNU-compatible x86-64 `.s` assembly with atomic file replacement.

## Quick Start

### Windows (Frontend, IR, Backend IL, & Test Suite)
```powershell
py cminorcc --capabilities
py cminorcc --dump-ir tests/examples/b3_loops_shortcircuit.cm
py cminorcc --emit-backend-ir --backend=llvm tests/examples/b2_recursion.cm -o b2.ll
py tests/run_tests.py
```

### Linux x86-64 / WSL2 (Full Native Assembly, Linking & Execution)
Install dependencies (`python3`, `gcc`, and `llvm` (`llc`) and/or `qbe`):
```bash
chmod +x cminorcc tests/test_linux_e2e.sh
./cminorcc --backend=llvm tests/examples/b1_precedence.cm -o b1.s
gcc -c b1.s -o b1.o
gcc -no-pie b1.o -o b1
./b1
echo "exit=$?"
```
Run the full automated suites on Linux:
```bash
make test
make test-e2e
```
