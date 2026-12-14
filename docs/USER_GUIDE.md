# C Minor Compiler — User Guide (CM-DEL-002)

## 1. Accepted Language Profile

C Minor is a course-defined teaching subset of C:
- **Types**: Signed 32-bit `int` (two's-complement) for locals, parameters, and expressions; `void` only as a function return type or `(void)` empty parameter list.
- **Literals**: Decimal integer literals `0` or `[1-9][0-9]*` up to `2147483647`.
- **Operators**: `+`, `-`, `*`, `/`, `%`, `<`, `<=`, `>`, `>=`, `==`, `!=`, `!`, `&&` (short-circuit), `||` (short-circuit), `=` (assignment to modifiable `int` identifier).
- **Statements**: Blocks `{ ... }`, local declarations `int x;` / `int x = expr;`, expression statements, empty statements `;`, `if`/`else`, `while`, `for` (with optional init/cond/update and `for`-scoped `int` init), `break`, `continue`, `return` / `return expr;`.
- **Functions**: Forward prototypes and definitions with `0..6` `int` parameters, direct/mutual recursion, and exactly one `int main(void)` returning an explicit top-level `return <expr>;` at the end of every `int` function.
- **Comments & Whitespace**: `//` line comments, non-nested `/* ... */` block comments, ASCII whitespace, LF and CRLF line endings.

### Exclusions
- **Preprocessing**: `#include`, `#define`, `#if`, `%:`, etc., and `\`-newline line splicing are rejected (`UNSUPPORTED_PREPROCESSING_DIRECTIVE`, `UNSUPPORTED_LINE_SPLICING`).
- **Unsupported Types/Constructs**: `char`, `bool`, `unsigned`, `float`, `double`, pointers, arrays, structs, globals, hex/octal/binary/float literals, string/char literals, `++`, `--`, compound assignments, bitwise/shifts, `?:`, casts, comma operator, `do-while`, `switch/case`, `goto`/labels, variadics, and external library calls.

## 2. Driver Flags (`cminorcc`)

| Flag | Description |
| :--- | :--- |
| `cminorcc input.cm [-o out.s]` | Compile `.cm` or `.c` to GNU x86-64 `.s` (default `<stem>.s`). |
| `--check` | Run lexer, parser, and semantic checks only (no backend). |
| `--dump-tokens` | Print token stream with spans to `stdout`. |
| `--dump-ast` | Print AST with source spans to `stdout`. |
| `--dump-symbols` | Print scopes, symbols, signatures, and resolutions to `stdout`. |
| `--dump-ir` | Print Student TAC IR to `stdout`. |
| `--emit-backend-ir` | Emit `.ll` (LLVM) or `.ssa` (QBE) to `-o PATH` or `stdout`. |
| `--backend=llvm\|qbe` | Select native backend (`llvm` is default). |
| `--capabilities` | Report language version, target, backends, limits, and exclusions. |
| `--help`, `-h` | Show usage summary. |
| `--version` | Show compiler version. |

*Note*: `--check`, `--dump-*`, `--emit-backend-ir`, `--capabilities`, `--help`, and `--version` are mutually exclusive.

## 3. Exit Codes

- `0`: Requested action succeeded.
- `1`: Source error, unsupported feature, I/O error, limit error, or backend error.
- `2`: Invalid command-line usage (`COMMAND_ERROR`).

## 4. Reference Environment & Limits

- **Target**: Linux x86-64, System V AMD64 ABI, ELF (`x86_64-pc-linux-gnu`).
- **Backends**: `llc -O0 -mtriple=x86_64-pc-linux-gnu -filetype=asm` (LLVM) or `qbe -t amd64_sysv` (QBE).
- **Documented Limits**: Max input 4 MiB (min 32 KiB), max tokens 500,000 (min 4,000), max nesting depth 256 (min 16), max 6 parameters per function.
