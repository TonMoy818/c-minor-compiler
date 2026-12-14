"""CLI driver for cminorcc (CM-CLI-001 through CM-CLI-005, CM-CG-005 through CM-CG-007)."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List, Optional, Tuple

from . import __version__
from .ast_nodes import dump_ast
from .backend_llvm import LLVMBackend
from .backend_qbe import QBEBackend
from .diagnostics import (
    BACKEND_ERROR,
    COMMAND_ERROR,
    DiagnosticEngine,
    IO_ERROR,
    SourceSpan,
)
from .ir import IRBuilder, dump_ir
from .lexer import Lexer, MAX_INPUT_BYTES, MAX_TOKENS
from .parser import MAX_NESTING_DEPTH, Parser
from .semantics import MAX_PARAMS, SemanticAnalyzer


SUPPORTED_BACKENDS = ("llvm", "qbe")
DEFAULT_BACKEND = "llvm"


def _query_tool_version(cmd: List[str]) -> str:
    exe = shutil.which(cmd[0])
    if exe is None:
        return "not installed in PATH"
    try:
        res = subprocess.run(cmd, shell=False, capture_output=True, text=True, timeout=5)
        out = (res.stdout or res.stderr or "").strip().splitlines()
        return out[0].strip() if out else f"installed ({exe})"
    except Exception as exc:
        return f"unavailable ({exc})"


def _print_help() -> None:
    print(
        """Usage: cminorcc [options] <input.cm|input.c> [-o <output>]

Modes (mutually exclusive):
  (default)             Compile C Minor source to GNU x86-64 assembly (.s)
  --check               Run lexical, syntax, and semantic checks only
  --dump-tokens         Print token stream to stdout
  --dump-ast            Print AST with source spans to stdout
  --dump-symbols        Print symbol table and resolutions to stdout
  --dump-ir             Print student TAC IR to stdout
  --emit-backend-ir     Emit backend IL (.ll for llvm, .ssa for qbe)
  --capabilities        Print supported language profile, backends, and limits
  --help, -h            Print this help message
  --version             Print compiler version

Options:
  -o <path>             Output file path (default: <input_stem>.s, or stdout for --emit-backend-ir)
  --backend=<name>      Select native backend: llvm (default) or qbe"""
    )


def _print_capabilities() -> None:
    llc_ver = _query_tool_version(["llc", "--version"])
    qbe_ver = _query_tool_version(["qbe", "-v"])
    print(
        f"""C Minor Compiler (cminorcc) {__version__}
Language profile: C Minor SRS 1.0 (teaching subset; not ISO C23)
Target: Linux x86-64 (System V AMD64 ABI, ELF, x86_64-pc-linux-gnu)
Default backend: {DEFAULT_BACKEND}
Supported backends:
  - llvm: llc -O0 -mtriple=x86_64-pc-linux-gnu -filetype=asm ({llc_ver})
  - qbe:  qbe -t amd64_sysv ({qbe_ver})
Accepted source forms: single self-contained .cm or .c file
Preprocessing: disabled (directives and backslash-newline splicing rejected)
Exclusions: char, bool, unsigned, float/double, pointers, arrays, structs, globals,
  hex/octal/binary/float literals, strings/chars, ++/--, compound assignments,
  bitwise/shifts, ?:, casts, comma operator, do-while, switch/case, goto/labels,
  variadics, separate translation units, external library calls
Limits:
  - max input size: {MAX_INPUT_BYTES} bytes (minimum required: 32 KiB)
  - max tokens: {MAX_TOKENS} (minimum required: 4000)
  - max nesting depth: {MAX_NESTING_DEPTH} (minimum required: 16)
  - max parameters per function: {MAX_PARAMS}
Optional extensions: dual backend support (llvm and qbe via --backend=)"""
    )


def _parse_args(argv: List[str]) -> Tuple[Optional[dict], Optional[str]]:
    opts = {
        "mode": "compile",
        "backend": DEFAULT_BACKEND,
        "output": None,
        "input": None,
    }
    mode_flags = []
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ("--help", "-h"):
            mode_flags.append("help")
            opts["mode"] = "help"
        elif arg == "--version":
            mode_flags.append("version")
            opts["mode"] = "version"
        elif arg == "--capabilities":
            mode_flags.append("capabilities")
            opts["mode"] = "capabilities"
        elif arg == "--check":
            mode_flags.append("check")
            opts["mode"] = "check"
        elif arg == "--dump-tokens":
            mode_flags.append("dump-tokens")
            opts["mode"] = "dump-tokens"
        elif arg == "--dump-ast":
            mode_flags.append("dump-ast")
            opts["mode"] = "dump-ast"
        elif arg == "--dump-symbols":
            mode_flags.append("dump-symbols")
            opts["mode"] = "dump-symbols"
        elif arg == "--dump-ir":
            mode_flags.append("dump-ir")
            opts["mode"] = "dump-ir"
        elif arg == "--emit-backend-ir":
            mode_flags.append("emit-backend-ir")
            opts["mode"] = "emit-backend-ir"
        elif arg.startswith("--backend="):
            b = arg.split("=", 1)[1]
            if b not in SUPPORTED_BACKENDS:
                return None, f"unsupported backend '{b}' (supported: {', '.join(SUPPORTED_BACKENDS)})"
            opts["backend"] = b
        elif arg == "-o":
            if i + 1 >= len(argv):
                return None, "missing argument after '-o'"
            i += 1
            opts["output"] = argv[i]
        elif arg.startswith("-"):
            return None, f"unknown option '{arg}'"
        else:
            if opts["input"] is not None:
                return None, f"multiple input files specified ('{opts['input']}' and '{arg}'); expected exactly one"
            opts["input"] = arg
        i += 1

    if len(mode_flags) > 1:
        return None, f"mutually exclusive options specified: {', '.join('--' + m for m in mode_flags)}"

    if opts["mode"] in ("help", "version", "capabilities"):
        if opts["input"] is not None or opts["output"] is not None:
            return None, f"'--{opts['mode']}' does not take input or output file arguments"
        return opts, None

    if opts["input"] is None:
        return None, "no input file specified"

    if not (opts["input"].endswith(".cm") or opts["input"].endswith(".c")):
        return None, f"input file '{opts['input']}' must have '.cm' or '.c' extension"

    if opts["output"] is not None and opts["mode"] not in ("compile", "emit-backend-ir"):
        return None, f"'-o' cannot be used with '--{opts['mode']}'"

    return opts, None


def _default_asm_path(input_path: str) -> str:
    p = Path(input_path)
    return str(p.with_suffix(".s"))


def _write_atomic_text(dest_path: str, content: str, diags: DiagnosticEngine) -> bool:
    dest = Path(dest_path)
    parent = dest.parent if str(dest.parent) else Path(".")
    tmp_path = None
    try:
        fd, tmp_path = tempfile.mkstemp(prefix=".cminorcc_", suffix=".tmp", dir=str(parent))
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        os.replace(tmp_path, str(dest))
        tmp_path = None
        return True
    except OSError as exc:
        diags.report(IO_ERROR, f"failed to write output file '{dest_path}': {exc}")
        return False
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def _invoke_backend_to_asm(backend: str, il_text: str, out_asm_path: str, diags: DiagnosticEngine) -> bool:
    dest = Path(out_asm_path)
    parent = dest.parent if str(dest.parent) else Path(".")
    tmp_il = None
    tmp_s = None
    try:
        il_suffix = ".ll" if backend == "llvm" else ".ssa"
        fd_il, tmp_il = tempfile.mkstemp(prefix=".cminorcc_il_", suffix=il_suffix, dir=str(parent))
        with os.fdopen(fd_il, "w", encoding="utf-8", newline="\n") as f:
            f.write(il_text)

        fd_s, tmp_s = tempfile.mkstemp(prefix=".cminorcc_asm_", suffix=".s", dir=str(parent))
        os.close(fd_s)
    except OSError as exc:
        diags.report(IO_ERROR, f"cannot create output/temporary file in '{parent}': {exc}")
        for p in (tmp_il, tmp_s):
            if p and os.path.exists(p):
                try:
                    os.remove(p)
                except OSError:
                    pass
        return False

    try:
        if backend == "llvm":
            cmd = ["llc", "-O0", "-mtriple=x86_64-pc-linux-gnu", "-filetype=asm", tmp_il, "-o", tmp_s]
        else:
            cmd = ["qbe", "-t", "amd64_sysv", "-o", tmp_s, tmp_il]

        try:
            res = subprocess.run(cmd, shell=False, capture_output=True, text=True, timeout=30)
        except FileNotFoundError:
            diags.report(
                BACKEND_ERROR,
                f"backend tool '{cmd[0]}' not found for command: {' '.join(cmd)}",
            )
            return False
        except subprocess.TimeoutExpired:
            diags.report(
                BACKEND_ERROR,
                f"backend tool '{cmd[0]}' timed out executing: {' '.join(cmd)}",
            )
            return False
        except OSError as exc:
            diags.report(
                BACKEND_ERROR,
                f"failed to invoke backend tool '{cmd[0]}' ({' '.join(cmd)}): {exc}",
            )
            return False

        if res.returncode != 0:
            err_detail = (res.stderr or res.stdout or "").strip()
            diags.report(
                BACKEND_ERROR,
                f"backend command failed (exit {res.returncode}): {' '.join(cmd)}"
                + (f" | {err_detail}" if err_detail else ""),
            )
            return False

        try:
            os.replace(tmp_s, str(dest))
            tmp_s = None
        except OSError as exc:
            diags.report(IO_ERROR, f"failed to finalize assembly output '{out_asm_path}': {exc}")
            return False

        return True
    finally:
        for p in (tmp_il, tmp_s):
            if p and os.path.exists(p):
                try:
                    os.remove(p)
                except OSError:
                    pass


def main(argv: Optional[List[str]] = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    opts, err = _parse_args(args)
    if err is not None:
        diags = DiagnosticEngine()
        diags.report(COMMAND_ERROR, err)
        diags.emit_all(sys.stderr)
        return 2

    assert opts is not None
    mode = opts["mode"]

    if mode == "help":
        _print_help()
        return 0
    if mode == "version":
        print(f"cminorcc {__version__}")
        return 0
    if mode == "capabilities":
        _print_capabilities()
        return 0

    input_path = opts["input"]
    diags = DiagnosticEngine()

    try:
        with open(input_path, "r", encoding="utf-8", errors="strict") as f:
            source = f.read()
    except UnicodeDecodeError:
        # Read with latin-1 so lexer can diagnose exact non-ASCII line/col
        try:
            with open(input_path, "r", encoding="latin-1") as f:
                source = f.read()
        except OSError as exc:
            diags.report(IO_ERROR, f"cannot read input file '{input_path}': {exc}")
            diags.emit_all(sys.stderr)
            return 1
    except OSError as exc:
        diags.report(IO_ERROR, f"cannot read input file '{input_path}': {exc}")
        diags.emit_all(sys.stderr)
        return 1

    # Stage 1: Lexical Analysis
    lexer = Lexer(source, input_path, diags)
    tokens = lexer.tokenize()
    if mode == "dump-tokens":
        if diags.has_errors:
            diags.emit_all(sys.stderr)
            return 1
        for tok in tokens:
            print(f"{tok.span.format_short()} {tok.kind} {tok.lexeme!r}")
        return 0

    if diags.has_errors:
        diags.emit_all(sys.stderr)
        return 1

    # Stage 2: Syntax Analysis & AST
    parser = Parser(tokens, diags)
    program = parser.parse()
    if mode == "dump-ast":
        if diags.has_errors:
            diags.emit_all(sys.stderr)
            return 1
        print(dump_ast(program))
        return 0

    if diags.has_errors:
        diags.emit_all(sys.stderr)
        return 1

    # Stage 3: Semantic Analysis
    sema = SemanticAnalyzer(diags)
    sema.analyze(program)
    if mode == "dump-symbols":
        if diags.has_errors:
            diags.emit_all(sys.stderr)
            return 1
        print(sema.dump_symbols())
        return 0

    if diags.has_errors:
        diags.emit_all(sys.stderr)
        return 1

    if mode == "check":
        return 0

    # Stage 4: Student IR
    ir_module = IRBuilder().build(program)
    if mode == "dump-ir":
        print(dump_ir(ir_module), end="")
        return 0

    # Stage 5: Backend IL Lowering
    backend = opts["backend"]
    if backend == "llvm":
        il_text = LLVMBackend().emit(ir_module)
    else:
        il_text = QBEBackend().emit(ir_module)

    if mode == "emit-backend-ir":
        if opts["output"] is not None:
            if not _write_atomic_text(opts["output"], il_text, diags):
                diags.emit_all(sys.stderr)
                return 1
        else:
            sys.stdout.write(il_text)
        return 0

    # Stage 6: Native Backend -> .s
    out_asm = opts["output"] if opts["output"] is not None else _default_asm_path(input_path)
    if not _invoke_backend_to_asm(backend, il_text, out_asm, diags):
        diags.emit_all(sys.stderr)
        return 1

    return 0
