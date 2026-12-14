# Run Evidence & Stage Traces (CM-SCP-006, CM-DEL-004)

## Test Suite Summary
`
Positive cases:   25 passed, 0 failed
Negative cases:   40 passed, 0 failed
CLI/determinism:  9 passed, 0 failed
Robustness (120): 120 passed, 0 failed
Total:            194 passed, 0 failed
`

## Tokens (b2_recursion.cm)
`
tests/examples/b2_recursion.cm:1:1 KW_INT 'int'
tests/examples/b2_recursion.cm:1:5 IDENT 'fact'
tests/examples/b2_recursion.cm:1:9 LPAREN '('
tests/examples/b2_recursion.cm:1:10 KW_INT 'int'
tests/examples/b2_recursion.cm:1:14 IDENT 'n'
tests/examples/b2_recursion.cm:1:15 RPAREN ')'
tests/examples/b2_recursion.cm:1:16 SEMI ';'
tests/examples/b2_recursion.cm:2:1 KW_INT 'int'
tests/examples/b2_recursion.cm:2:5 IDENT 'main'
tests/examples/b2_recursion.cm:2:9 LPAREN '('
tests/examples/b2_recursion.cm:2:10 KW_VOID 'void'
tests/examples/b2_recursion.cm:2:14 RPAREN ')'
tests/examples/b2_recursion.cm:2:16 LBRACE '{'
tests/examples/b2_recursion.cm:3:5 KW_IF 'if'
tests/examples/b2_recursion.cm:3:8 LPAREN '('
tests/examples/b2_recursion.cm:3:9 IDENT 'fact'
tests/examples/b2_recursion.cm:3:13 LPAREN '('
tests/examples/b2_recursion.cm:3:14 INT_LIT '5'
tests/examples/b2_recursion.cm:3:15 RPAREN ')'
tests/examples/b2_recursion.cm:3:17 NE '!='
tests/examples/b2_recursion.cm:3:20 INT_LIT '120'
tests/examples/b2_recursion.cm:3:23 RPAREN ')'
tests/examples/b2_recursion.cm:3:25 KW_RETURN 'return'
tests/examples/b2_recursion.cm:3:32 INT_LIT '1'
tests/examples/b2_recursion.cm:3:33 SEMI ';'
tests/examples/b2_recursion.cm:4:5 KW_RETURN 'return'
tests/examples/b2_recursion.cm:4:12 INT_LIT '0'
tests/examples/b2_recursion.cm:4:13 SEMI ';'
tests/examples/b2_recursion.cm:5:1 RBRACE '}'
tests/examples/b2_recursion.cm:6:1 KW_INT 'int'
tests/examples/b2_recursion.cm:6:5 IDENT 'fact'
tests/examples/b2_recursion.cm:6:9 LPAREN '('
tests/examples/b2_recursion.cm:6:10 KW_INT 'int'
tests/examples/b2_recursion.cm:6:14 IDENT 'n'
tests/examples/b2_recursion.cm:6:15 RPAREN ')'
tests/examples/b2_recursion.cm:6:17 LBRACE '{'
tests/examples/b2_recursion.cm:7:5 KW_IF 'if'
tests/examples/b2_recursion.cm:7:8 LPAREN '('
tests/examples/b2_recursion.cm:7:9 IDENT 'n'
tests/examples/b2_recursion.cm:7:11 LE '<='
tests/examples/b2_recursion.cm:7:14 INT_LIT '1'
tests/examples/b2_recursion.cm:7:15 RPAREN ')'
tests/examples/b2_recursion.cm:7:17 KW_RETURN 'return'
tests/examples/b2_recursion.cm:7:24 INT_LIT '1'
tests/examples/b2_recursion.cm:7:25 SEMI ';'
tests/examples/b2_recursion.cm:8:5 KW_RETURN 'return'
tests/examples/b2_recursion.cm:8:12 IDENT 'n'
tests/examples/b2_recursion.cm:8:14 STAR '*'
tests/examples/b2_recursion.cm:8:16 IDENT 'fact'
tests/examples/b2_recursion.cm:8:20 LPAREN '('
tests/examples/b2_recursion.cm:8:21 IDENT 'n'
tests/examples/b2_recursion.cm:8:23 MINUS '-'
tests/examples/b2_recursion.cm:8:25 INT_LIT '1'
tests/examples/b2_recursion.cm:8:26 RPAREN ')'
tests/examples/b2_recursion.cm:8:27 SEMI ';'
tests/examples/b2_recursion.cm:9:1 RBRACE '}'
tests/examples/b2_recursion.cm:10:1 EOF ''
`

## AST (b2_recursion.cm)
`
Program [1:1-9:1]
  FunctionDecl(int fact(int n)) [1:1-1:16]
  FunctionDef(int main(void)) [2:1-5:1]
    Block [2:16-5:1]
      IfStmt [3:5-3:33]
        Cond:
          Binary(!=) [3:9-3:22]
            Call(fact) [3:9-3:15]
              IntLiteral(5) [3:14]
            IntLiteral(120) [3:20-3:22]
        Then:
          ReturnStmt [3:25-3:33]
            IntLiteral(1) [3:32]
      ReturnStmt [4:5-4:13]
        IntLiteral(0) [4:12]
  FunctionDef(int fact(int n)) [6:1-9:1]
    Block [6:17-9:1]
      IfStmt [7:5-7:25]
        Cond:
          Binary(<=) [7:9-7:14]
            VarRef(n) [7:9]
            IntLiteral(1) [7:14]
        Then:
          ReturnStmt [7:17-7:25]
            IntLiteral(1) [7:24]
      ReturnStmt [8:5-8:27]
        Binary(*) [8:12-8:26]
          VarRef(n) [8:12]
          Call(fact) [8:16-8:26]
            Binary(-) [8:21-8:25]
              VarRef(n) [8:21]
              IntLiteral(1) [8:25]
`

## Symbols (b2_recursion.cm)
`
Scopes:
  scope#0 kind=file parent=none label=<file>
  scope#1 kind=function parent=0 label=fn:main
  scope#2 kind=function parent=0 label=fn:fact
Symbols:
  sym#0 name=fact kind=function type=int scope=0 loc=tests/examples/b2_recursion.cm:1:1 sig=(int)->int defined=True
  sym#1 name=main kind=function type=int scope=0 loc=tests/examples/b2_recursion.cm:2:1 sig=(void)->int defined=True
  sym#2 name=n kind=param type=int scope=2 loc=tests/examples/b2_recursion.cm:6:10
Resolutions:
  tests/examples/b2_recursion.cm:3:9 'fact' -> sym#0 (function)
  tests/examples/b2_recursion.cm:7:9 'n' -> sym#2 (param)
  tests/examples/b2_recursion.cm:8:12 'n' -> sym#2 (param)
  tests/examples/b2_recursion.cm:8:16 'fact' -> sym#0 (function)
  tests/examples/b2_recursion.cm:8:21 'n' -> sym#2 (param)
`

## Student IR (b3_loops_shortcircuit.cm)
`
func int @main(void):
  slots: s0_sum(local), s1_touched(local), s2_i(local), s3_sum(local), s4_sc_and(temp), s5_sc_or(temp)
  entry:
    t0 = const 0
    store s0_sum, t0
    t1 = const 0
    store s1_touched, t1
    t2 = const 1
    store s2_i, t2
    jmp for_cond_0
  for_cond_0:
    t3 = load s2_i
    t4 = const 5
    t5 = cmp_le t3, t4
    br_cond t5, for_body_1, for_end_3
  for_body_1:
    t6 = load s2_i
    t7 = const 3
    t8 = cmp_eq t6, t7
    br_cond t8, if_then_4, if_end_5
  if_then_4:
    jmp for_upd_2
    jmp if_end_5
  if_end_5:
    t9 = const 9
    store s3_sum, t9
    t10 = load s3_sum
    t11 = const 1
    t12 = add t10, t11
    store s3_sum, t12
    t13 = load s0_sum
    t14 = load s2_i
    t15 = add t13, t14
    store s0_sum, t15
    jmp for_upd_2
  for_upd_2:
    t16 = load s2_i
    t17 = const 1
    t18 = add t16, t17
    store s2_i, t18
    jmp for_cond_0
  for_end_3:
    t19 = const 0
    br_cond t19, and_rhs_8, and_false_10
  and_rhs_8:
    t20 = const 1
    store s1_touched, t20
    br_cond t20, and_true_9, and_false_10
  and_true_9:
    t21 = const 1
    store s4_sc_and, t21
    jmp and_end_11
  and_false_10:
    t22 = const 0
    store s4_sc_and, t22
    jmp and_end_11
  and_end_11:
    t23 = load s4_sc_and
    br_cond t23, if_then_6, if_end_7
  if_then_6:
    t24 = const 1
    ret t24
    jmp if_end_7
  if_end_7:
    t25 = const 1
    br_cond t25, or_true_15, or_rhs_14
  or_rhs_14:
    t26 = const 2
    store s1_touched, t26
    br_cond t26, or_true_15, or_false_16
  or_true_15:
    t27 = const 1
    store s5_sc_or, t27
    jmp or_end_17
  or_false_16:
    t28 = const 0
    store s5_sc_or, t28
    jmp or_end_17
  or_end_17:
    t29 = load s5_sc_or
    br_cond t29, if_then_12, if_end_13
  if_then_12:
    jmp if_end_13
  if_end_13:
    t30 = load s0_sum
    t31 = const 12
    t32 = cmp_ne t30, t31
    br_cond t32, if_then_18, if_end_19
  if_then_18:
    t33 = const 1
    ret t33
    jmp if_end_19
  if_end_19:
    t34 = load s1_touched
    t35 = const 0
    t36 = cmp_ne t34, t35
    br_cond t36, if_then_20, if_end_21
  if_then_20:
    t37 = const 1
    ret t37
    jmp if_end_21
  if_end_21:
    t38 = const 0
    ret t38
`

## LLVM IR (b2_recursion.cm)
`
; Generated by cminorcc (LLVM backend)
target triple = "x86_64-pc-linux-gnu"

define i32 @main() {
entry:
  %call0 = call i32 @fact(i32 5)
  %cmp1 = icmp ne i32 %call0, 120
  %bool2 = zext i1 %cmp1 to i32
  %br_cmp3 = icmp ne i32 %bool2, 0
  br i1 %br_cmp3, label %if_then_0, label %if_end_1
if_then_0:
  ret i32 1
if_end_1:
  ret i32 0
}

define i32 @fact(i32 %arg0) {
entry:
  %s0_n = alloca i32, align 4
  store i32 %arg0, ptr %s0_n, align 4
  %ld0 = load i32, ptr %s0_n, align 4
  %cmp1 = icmp sle i32 %ld0, 1
  %bool2 = zext i1 %cmp1 to i32
  %br_cmp3 = icmp ne i32 %bool2, 0
  br i1 %br_cmp3, label %if_then_0, label %if_end_1
if_then_0:
  ret i32 1
if_end_1:
  %ld4 = load i32, ptr %s0_n, align 4
  %ld5 = load i32, ptr %s0_n, align 4
  %bin6 = sub i32 %ld5, 1
  %call7 = call i32 @fact(i32 %bin6)
  %bin8 = mul i32 %ld4, %call7
  ret i32 %bin8
}
`

## QBE IL (b2_recursion.cm)
`
# Generated by cminorcc (QBE backend)

export function w $main() {
@start
  %call0 =w call $fact(w 5)
  %cmp1 =w cnew %call0, 120
  jnz %cmp1, @if_then_0, @if_end_1
@if_then_0
  ret 1
@if_end_1
  ret 0
}

function w $fact(w %arg0) {
@start
  %s0_n =l alloc4 4
  storew %arg0, %s0_n
  %ld0 =w loadw %s0_n
  %cmp1 =w cslew %ld0, 1
  jnz %cmp1, @if_then_0, @if_end_1
@if_then_0
  ret 1
@if_end_1
  %ld2 =w loadw %s0_n
  %ld3 =w loadw %s0_n
  %bin4 =w sub %ld3, 1
  %call5 =w call $fact(w %bin4)
  %bin6 =w mul %ld2, %call5
  ret %bin6
}
`
