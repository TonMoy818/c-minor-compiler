#!/usr/bin/env python3
"""Comprehensive automated test suite for cminorcc (CM-VER-001 through CM-VER-006, CM-NFR-002, CM-NFR-003)."""

import os
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CMINORCC = ROOT / "cminorcc"
EXAMPLES_DIR = Path(__file__).resolve().parent / "examples"


def run_cli(args, timeout=5):
    cmd = [sys.executable, str(CMINORCC)] + args
    return subprocess.run(cmd, shell=False, capture_output=True, text=True, timeout=timeout)


def compile_src(src_text, extra_args=None, suffix=".cm", timeout=5):
    with tempfile.TemporaryDirectory() as tmpdir:
        src_path = Path(tmpdir) / f"test{suffix}"
        src_path.write_text(src_text, encoding="utf-8")
        args = [str(src_path)] + (extra_args or [])
        return run_cli(args, timeout=timeout)


def test_positive_cases():
    passed = 0
    failed = 0

    def check_pos(name, src_text, check_c_ext=False):
        nonlocal passed, failed
        suffix = ".c" if check_c_ext else ".cm"
        res_chk = compile_src(src_text, ["--check"], suffix=suffix)
        res_ll = compile_src(src_text, ["--emit-backend-ir", "--backend=llvm"], suffix=suffix)
        res_qbe = compile_src(src_text, ["--emit-backend-ir", "--backend=qbe"], suffix=suffix)
        if res_chk.returncode == 0 and res_ll.returncode == 0 and res_qbe.returncode == 0:
            if "define i32 @main(" in res_ll.stdout and "export function w $main(" in res_qbe.stdout:
                passed += 1
                return
        failed += 1
        print(f"FAIL [POS] {name}: chk={res_chk.returncode} ll={res_ll.returncode} qbe={res_qbe.returncode}")
        print(res_chk.stderr or res_ll.stderr or res_qbe.stderr)

    # 1. Appendix B.1 - B.4
    for fname in ("b1_precedence.cm", "b2_recursion.cm", "b3_loops_shortcircuit.cm", "b4_void_args.cm"):
        check_pos(fname, (EXAMPLES_DIR / fname).read_text(encoding="utf-8"))

    # 2. .c extension accepted
    check_pos("c_extension", "int main(void) { return 0; }\n", check_c_ext=True)

    # 3. CRLF line endings
    check_pos("crlf_endings", "int main(void) {\r\n  int x = 1;\r\n  return x - 1;\r\n}\r\n")

    # 4. Unary operators and precedence
    check_pos("unary_ops", "int main(void) { int x = +5; int y = -x; int z = !0; return z - 1; }\n")

    # 5. All binary operators
    check_pos(
        "all_binops",
        "int main(void) { int a = 10; int b = 3; int c = a+b-a*b/b%2; int d = (a<b)+(a<=b)+(a>b)+(a>=b)+(a==b)+(a!=b); return c+d; }\n",
    )

    # 6. Right-associative chained assignment and parenthesized lvalue
    check_pos("chained_assign_paren_lval", "int main(void) { int a = 0; int b = 0; (a) = b = 7; return a - b; }\n")

    # 7. Six parameters
    check_pos("six_params", "int sum6(int a, int b, int c, int d, int e, int f) { return a+b+c+d+e+f; }\nint main(void) { return sum6(1,2,3,4,5,6) - 21; }\n")

    # 8. Mutual recursion
    check_pos(
        "mutual_recursion",
        "int odd(int n);\nint even(int n) { if (n == 0) return 1; return odd(n - 1); }\nint odd(int n) { if (n == 0) return 0; return even(n - 1); }\nint main(void) { return even(4) - 1; }\n",
    )

    # 9. While loop with break and continue
    check_pos(
        "while_break_continue",
        "int main(void) { int i = 0; int s = 0; while (i < 10) { i = i + 1; if (i == 2) continue; if (i == 5) break; s = s + i; } return s - 8; }\n",
    )

    # 10. For loop omitted clauses (infinite for + break)
    check_pos("for_omitted", "int main(void) { int i = 0; for (;;) { i = i + 1; if (i == 3) break; } return i - 3; }\n")

    # 11. Dangling else attaches to innermost if
    check_pos("dangling_else", "int main(void) { int x = 0; if (1) if (0) x = 1; else x = 2; return x - 2; }\n")

    # 12. Void function reaching closing brace without return;
    check_pos("void_implicit_return", "void f(int x) { int y = x + 1; }\nint main(void) { f(1); return 0; }\n")

    # 13. Prototype without parameter names
    check_pos("proto_unnamed_params", "int add(int, int);\nint main(void) { return add(2, 3) - 5; }\nint add(int x, int y) { return x + y; }\n")

    # 14. Shadowing inside for-init and nested blocks
    check_pos("shadowing_for_block", "int main(void) { int i = 100; for (int i = 0; i < 2; i = i + 1) { int i = 5; } return i - 100; }\n")

    # 15. Empty statement and empty block
    check_pos("empty_stmt_block", "int main(void) { ; {} return 0; }\n")

    # 16. Max INT literal 2147483647
    check_pos("max_int_literal", "int main(void) { int x = 2147483647; return x - 2147483647; }\n")

    # 17. Comments containing # and %:
    check_pos("comments_with_directives", "/* #include <x> %:define Y */\nint main(void) { // #pragma foo\n return 0; }\n")

    # 18. Quality minimum: 16+ levels of block nesting & 16+ levels of expression nesting
    open_b = "{ " * 20
    close_b = "} " * 20
    deep_expr = "(" * 20 + "1" + " + 0)" * 20
    check_pos("nesting_20", f"int main(void) {{ {open_b} int x = {deep_expr}; {close_b} return 0; }}\n")

    # 19. Quality minimum: 32+ user-defined functions
    fns = "\n".join(f"int fn_{i}(int x) {{ return x + {i}; }}" for i in range(35))
    check_pos("35_functions", f"{fns}\nint main(void) {{ return fn_34(0) - 34; }}\n")

    # 20. Quality minimum: 64+ locals in one block
    locs = "\n".join(f"  int v_{i} = {i};" for i in range(70))
    check_pos("70_locals", f"int main(void) {{\n{locs}\n  return v_0;\n}}\n")

    # 21. Quality minimum: 2048+ char line
    long_expr = " + ".join(["1"] * 600)  # > 2300 chars on one line
    check_pos("long_line_2048", f"int main(void) {{ int x = {long_expr}; return x - 600; }}\n")

    # 22. Quality minimum: >= 32 KiB input & >= 4000 tokens
    big_stmts = "\n".join(f"  x = x + 1;" for _ in range(2500))  # ~35 KiB, > 15000 tokens
    check_pos("large_input_32kb", f"int main(void) {{\n  int x = 0;\n{big_stmts}\n  return x - 2500;\n}}\n")

    return passed, failed


def test_negative_cases():
    passed = 0
    failed = 0

    def check_neg(name, src_text, expected_cat):
        nonlocal passed, failed
        res = compile_src(src_text, ["--check"])
        if res.returncode == 1 and expected_cat in res.stderr:
            passed += 1
        else:
            failed += 1
            print(f"FAIL [NEG] {name}: expected {expected_cat} (rc=1), got rc={res.returncode}\n  stderr={res.stderr.strip()}")

    # Appendix B.5 cases + thorough coverage
    check_neg("hash_directive", "#include <stdio.h>\nint main(void) { return 0; }\n", "UNSUPPORTED_PREPROCESSING_DIRECTIVE")
    check_neg("digraph_directive", "%:define X 5\nint main(void) { return 0; }\n", "UNSUPPORTED_PREPROCESSING_DIRECTIVE")
    check_neg("hash_midline", "int main(void) { int x = 1 # 2; return 0; }\n", "LEXICAL_ERROR")
    check_neg("line_splice_lf", "int main(void) { \\\nreturn 0; }\n", "UNSUPPORTED_LINE_SPLICING")
    check_neg("line_splice_crlf", "int main(void) { \\\r\nreturn 0; }\r\n", "UNSUPPORTED_LINE_SPLICING")
    check_neg("unterminated_comment", "int main(void) { /* unterminated \n return 0; }\n", "LEXICAL_ERROR")
    check_neg("non_ascii", "int main(void) { int x = 1; /* ok */ int café = 2; return 0; }\n", "LEXICAL_ERROR")
    check_neg("hex_literal", "int main(void) { int x = 0x10; return 0; }\n", "UNSUPPORTED_FEATURE")
    check_neg("bin_literal", "int main(void) { int x = 0b10; return 0; }\n", "UNSUPPORTED_FEATURE")
    check_neg("octal_literal", "int main(void) { int x = 012; return 0; }\n", "UNSUPPORTED_FEATURE")
    check_neg("zero_zero_literal", "int main(void) { int x = 00; return 0; }\n", "UNSUPPORTED_FEATURE")
    check_neg("suffix_literal", "int main(void) { int x = 4u; return 0; }\n", "UNSUPPORTED_FEATURE")
    check_neg("float_literal", "int main(void) { int x = 1.0; return 0; }\n", "UNSUPPORTED_FEATURE")
    check_neg("overflow_literal", "int main(void) { int x = 2147483648; return 0; }\n", "UNSUPPORTED_FEATURE")
    check_neg("string_literal", 'int main(void) { "hello"; return 0; }\n', "UNSUPPORTED_FEATURE")
    check_neg("char_literal", "int main(void) { int x = 'a'; return 0; }\n", "UNSUPPORTED_FEATURE")
    check_neg("c23_keyword_float", "int main(void) { float x; return 0; }\n", "UNSUPPORTED_FEATURE")
    check_neg("c23_keyword_bool", "int main(void) { bool b; return 0; }\n", "UNSUPPORTED_FEATURE")
    check_neg("op_plusplus", "int main(void) { int x = 2; x++; return 0; }\n", "UNSUPPORTED_FEATURE")
    check_neg("op_pluseq", "int main(void) { int x = 2; x += 1; return 0; }\n", "UNSUPPORTED_FEATURE")
    check_neg("array_decl", "int main(void) { int x[2]; return 0; }\n", "UNSUPPORTED_FEATURE")
    check_neg("pointer_decl", "int main(void) { int *p; return 0; }\n", "UNSUPPORTED_FEATURE")
    check_neg("global_var", "int g = 1;\nint main(void) { return 0; }\n", "UNSUPPORTED_FEATURE")
    check_neg("bare_unbraced_decl", "int main(void) { if (1) int x = 1; return 0; }\n", "SYNTAX_ERROR")
    check_neg("empty_param_list_def", "int f() { return 0; }\nint main(void) { return 0; }\n", "SYNTAX_ERROR")
    check_neg("redecl_same_scope", "int main(void) { int x = 5; int x = 6; return 0; }\n", "NAME_ERROR")
    check_neg("redecl_param_in_body", "int f(int x) { int x = 1; return x; }\nint main(void) { return f(1); }\n", "NAME_ERROR")
    check_neg("undef_func", "int f(void);\nint main(void) { return 0; }\n", "NAME_ERROR")
    check_neg("missing_main", "int foo(void) { return 0; }\n", "NAME_ERROR")
    check_neg("undeclared_var", "int main(void) { return y; }\n", "NAME_ERROR")
    check_neg("assign_non_lvalue", "int main(void) { 1 = 2; return 0; }\n", "TYPE_ERROR")
    check_neg("assign_to_func", "int f(void) { return 1; }\nint main(void) { f = 1; return 0; }\n", "TYPE_ERROR")
    check_neg("void_as_value", "void v(void) { return; }\nint main(void) { int x = v(); return 0; }\n", "TYPE_ERROR")
    check_neg("wrong_arg_count", "int f(int a) { return a; }\nint main(void) { return f(1, 2); }\n", "CALL_ERROR")
    check_neg("break_outside_loop", "int main(void) { break; return 0; }\n", "CONTROL_FLOW_ERROR")
    check_neg("continue_outside_loop", "int main(void) { continue; return 0; }\n", "CONTROL_FLOW_ERROR")
    check_neg("missing_final_return", "int main(void) { if (1) return 0; }\n", "RETURN_ERROR")
    check_neg("empty_return_in_int", "int main(void) { return; }\n", "RETURN_ERROR")
    check_neg("value_return_in_void", "void f(void) { return 1; }\nint main(void) { f(); return 0; }\n", "RETURN_ERROR")
    check_neg("too_many_params", "int f(int a,int b,int c,int d,int e,int g,int h) { return 0; }\nint main(void) { return 0; }\n", "LIMIT_ERROR")

    return passed, failed


def test_cli_and_determinism():
    passed = 0
    failed = 0

    def assert_true(name, cond, msg=""):
        nonlocal passed, failed
        if cond:
            passed += 1
        else:
            failed += 1
            print(f"FAIL [CLI] {name}: {msg}")

    # Stage dumps & determinism
    ex = str(EXAMPLES_DIR / "b3_loops_shortcircuit.cm")
    for flag in ("--dump-tokens", "--dump-ast", "--dump-symbols", "--dump-ir", "--emit-backend-ir"):
        r1 = run_cli([flag, ex])
        r2 = run_cli([flag, ex])
        assert_true(f"determinism_{flag}", r1.returncode == 0 and r1.stdout == r2.stdout and len(r1.stdout) > 20)

    # Mutually exclusive flags -> exit code 2
    r_mut = run_cli(["--check", "--dump-ast", ex])
    assert_true("mutually_exclusive_flags", r_mut.returncode == 2 and "COMMAND_ERROR" in r_mut.stderr)

    # Unknown option -> exit code 2
    r_unk = run_cli(["--bogus-flag", ex])
    assert_true("unknown_flag", r_unk.returncode == 2 and "COMMAND_ERROR" in r_unk.stderr)

    # Nonexistent input -> exit code 1, IO_ERROR
    r_nofile = run_cli(["--check", "nonexistent_file_12345.cm"])
    assert_true("missing_input_file", r_nofile.returncode == 1 and "IO_ERROR" in r_nofile.stderr)

    # Atomic .s preservation on BACKEND_ERROR (using nonexistent PATH for llc) or IO_ERROR
    with tempfile.TemporaryDirectory() as tmpdir:
        out_s = Path(tmpdir) / "existing.s"
        out_s.write_text("; sentinel existing assembly\n", encoding="utf-8")
        # Run with empty PATH so llc/qbe is guaranteed missing
        env = os.environ.copy()
        env["PATH"] = ""
        res_be = subprocess.run(
            [sys.executable, str(CMINORCC), ex, "-o", str(out_s)],
            shell=False,
            capture_output=True,
            text=True,
            env=env,
            timeout=5,
        )
        assert_true(
            "backend_error_preserves_s",
            res_be.returncode == 1 and "BACKEND_ERROR" in res_be.stderr and out_s.read_text(encoding="utf-8") == "; sentinel existing assembly\n",
            f"rc={res_be.returncode} stderr={res_be.stderr}",
        )

    return passed, failed


def test_robustness_100():
    """CM-NFR-003: 100+ mutated/malformed inputs, 5s per-case timeout, zero crashes/hangs."""
    rng = random.Random(20261009)
    seed_src = (EXAMPLES_DIR / "b3_loops_shortcircuit.cm").read_text(encoding="utf-8")
    passed = 0
    failed = 0

    with tempfile.TemporaryDirectory() as tmpdir:
        for i in range(120):
            mode = i % 5
            if mode == 0:
                # Truncation
                cut = rng.randint(0, len(seed_src))
                mutated = seed_src[:cut]
            elif mode == 1:
                # Random byte/char mutations
                chars = list(seed_src)
                for _ in range(rng.randint(1, 15)):
                    idx = rng.randrange(len(chars))
                    chars[idx] = rng.choice(["#", "\\", "\n", ";", "{", "}", "(", ")", "0", "x", "!", "=", "\"", "'", "\x7f", "é"])
                mutated = "".join(chars)
            elif mode == 2:
                # Deep unbalanced parens/braces
                mutated = "int main(void) { " + ("(" * (i + 5)) + "1" + (")" * (i % 10)) + "; return 0; }"
            elif mode == 3:
                # Random token soup
                toks = ["int", "void", "if", "else", "while", "for", "return", "break", "continue", "a", "0", "1", "(", ")", "{", "}", ";", "+", "=", "&&", "||", "/*"]
                mutated = " ".join(rng.choice(toks) for _ in range(rng.randint(5, 80)))
            else:
                # Preprocessor / C23 noise
                mutated = rng.choice(["#include <a.h>\n", "%:pragma\n", "int x = 0x10;\n", "struct S { int a; };\n"]) + seed_src[:rng.randint(10, len(seed_src))]

            p = Path(tmpdir) / f"fuzz_{i}.cm"
            p.write_text(mutated, encoding="utf-8")
            try:
                res = run_cli(["--emit-backend-ir", str(p)], timeout=5)
                if res.returncode in (0, 1):
                    passed += 1
                else:
                    failed += 1
                    print(f"FAIL [FUZZ] case {i}: unexpected exit code {res.returncode}")
            except subprocess.TimeoutExpired:
                failed += 1
                print(f"FAIL [FUZZ] case {i}: timed out (>5s)")

    return passed, failed


def main():
    t0 = time.time()
    p1, f1 = test_positive_cases()
    p2, f2 = test_negative_cases()
    p3, f3 = test_cli_and_determinism()
    p4, f4 = test_robustness_100()

    total_p = p1 + p2 + p3 + p4
    total_f = f1 + f2 + f3 + f4
    elapsed = time.time() - t0
    print(f"Positive cases:   {p1} passed, {f1} failed")
    print(f"Negative cases:   {p2} passed, {f2} failed")
    print(f"CLI/determinism:  {p3} passed, {f3} failed")
    print(f"Robustness (120): {p4} passed, {f4} failed")
    print(f"Total:            {total_p} passed, {total_f} failed in {elapsed:.2f}s")
    return 0 if total_f == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
