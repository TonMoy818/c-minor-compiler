"""Student Three-Address Code (TAC) Intermediate Representation (CM-IR-001 through CM-IR-004)."""

from dataclasses import dataclass, field
from typing import List, Optional, Tuple, Union
from .ast_nodes import (
    AssignExpr,
    BinaryExpr,
    BlockStmt,
    BreakStmt,
    CallExpr,
    ContinueStmt,
    Expr,
    ExprStmt,
    ForStmt,
    FunctionDef,
    IfStmt,
    IntLiteral,
    LocalDecl,
    ParenExpr,
    Program,
    ReturnStmt,
    Stmt,
    UnaryExpr,
    VarRef,
    WhileStmt,
)


@dataclass
class IRSlot:
    slot_name: str
    origin: str  # "param" | "local" | "temp"


@dataclass
class IRInstr:
    op: str
    dest: Optional[str] = None
    args: Tuple[str, ...] = ()
    label: Optional[str] = None
    true_label: Optional[str] = None
    false_label: Optional[str] = None


@dataclass
class IRFunction:
    name: str
    return_type: str  # "int" | "void"
    params: List[Tuple[str, str]]  # [(param_reg, slot_name), ...]
    slots: List[IRSlot]
    instrs: List[IRInstr]


@dataclass
class IRModule:
    functions: List[IRFunction]


class IRBuilder:
    """Lowers semantically validated AST to Student TAC IR."""

    def __init__(self) -> None:
        self._temp_id = 0
        self._label_id = 0
        self._slot_id = 0
        self._slots: List[IRSlot] = []
        self._instrs: List[IRInstr] = []
        self._loop_stack: List[Tuple[str, str]] = []  # (continue_label, break_label)

    def _new_temp(self) -> str:
        name = f"t{self._temp_id}"
        self._temp_id += 1
        return name

    def _new_label(self, hint: str = "L") -> str:
        name = f"{hint}_{self._label_id}"
        self._label_id += 1
        return name

    def _new_slot(self, name: str, origin: str) -> str:
        slot = f"s{self._slot_id}_{name}"
        self._slot_id += 1
        self._slots.append(IRSlot(slot_name=slot, origin=origin))
        return slot

    def _emit(self, instr: IRInstr) -> None:
        self._instrs.append(instr)

    def build(self, program: Program) -> IRModule:
        funcs: List[IRFunction] = []
        for item in program.items:
            if isinstance(item, FunctionDef):
                funcs.append(self._lower_function(item))
        return IRModule(functions=funcs)

    def _lower_function(self, fdef: FunctionDef) -> IRFunction:
        self._temp_id = 0
        self._label_id = 0
        self._slot_id = 0
        self._slots = []
        self._instrs = []
        self._loop_stack = []
        self._sym_to_slot: dict = {}

        params: List[Tuple[str, str]] = []
        for idx, p in enumerate(fdef.params):
            preg = f"arg{idx}"
            slot = self._new_slot(p.name or f"p{idx}", "param")
            if p.symbol_id is not None:
                self._sym_to_slot[p.symbol_id] = slot
            params.append((preg, slot))
            self._emit(IRInstr(op="STORE", dest=slot, args=(preg,)))

        self._lower_block(fdef.body)

        if fdef.return_type == "void":
            if not self._instrs or self._instrs[-1].op != "RET":
                self._emit(IRInstr(op="RET"))

        return IRFunction(
            name=fdef.name,
            return_type=fdef.return_type,
            params=params,
            slots=self._slots,
            instrs=self._instrs,
        )

    def _lower_block(self, block: BlockStmt) -> None:
        for item in block.items:
            if isinstance(item, LocalDecl):
                slot = self._new_slot(item.name, "local")
                if item.symbol_id is not None:
                    self._sym_to_slot[item.symbol_id] = slot
                if item.init is not None:
                    val = self._lower_expr(item.init)
                    self._emit(IRInstr(op="STORE", dest=slot, args=(val,)))
            else:
                self._lower_stmt(item)

    def _lower_stmt(self, stmt: Stmt) -> None:
        if isinstance(stmt, BlockStmt):
            self._lower_block(stmt)
        elif isinstance(stmt, ExprStmt):
            if stmt.expr is not None:
                self._lower_expr(stmt.expr)
        elif isinstance(stmt, IfStmt):
            l_then = self._new_label("if_then")
            l_else = self._new_label("if_else") if stmt.else_branch else None
            l_end = self._new_label("if_end")
            cond_val = self._lower_expr(stmt.cond)
            self._emit(IRInstr(
                op="BR_COND",
                args=(cond_val,),
                true_label=l_then,
                false_label=l_else if l_else else l_end,
            ))
            self._emit(IRInstr(op="LABEL", label=l_then))
            self._lower_stmt(stmt.then_branch)
            self._emit(IRInstr(op="JMP", label=l_end))
            if stmt.else_branch is not None and l_else is not None:
                self._emit(IRInstr(op="LABEL", label=l_else))
                self._lower_stmt(stmt.else_branch)
                self._emit(IRInstr(op="JMP", label=l_end))
            self._emit(IRInstr(op="LABEL", label=l_end))
        elif isinstance(stmt, WhileStmt):
            l_cond = self._new_label("while_cond")
            l_body = self._new_label("while_body")
            l_end = self._new_label("while_end")
            self._emit(IRInstr(op="JMP", label=l_cond))
            self._emit(IRInstr(op="LABEL", label=l_cond))
            cond_val = self._lower_expr(stmt.cond)
            self._emit(IRInstr(op="BR_COND", args=(cond_val,), true_label=l_body, false_label=l_end))
            self._emit(IRInstr(op="LABEL", label=l_body))
            self._loop_stack.append((l_cond, l_end))
            self._lower_stmt(stmt.body)
            self._loop_stack.pop()
            self._emit(IRInstr(op="JMP", label=l_cond))
            self._emit(IRInstr(op="LABEL", label=l_end))
        elif isinstance(stmt, ForStmt):
            l_cond = self._new_label("for_cond")
            l_body = self._new_label("for_body")
            l_upd = self._new_label("for_upd")
            l_end = self._new_label("for_end")

            if stmt.init is not None:
                if isinstance(stmt.init, LocalDecl):
                    slot = self._new_slot(stmt.init.name, "local")
                    if stmt.init.symbol_id is not None:
                        self._sym_to_slot[stmt.init.symbol_id] = slot
                    if stmt.init.init is not None:
                        val = self._lower_expr(stmt.init.init)
                        self._emit(IRInstr(op="STORE", dest=slot, args=(val,)))
                else:
                    self._lower_expr(stmt.init)

            self._emit(IRInstr(op="JMP", label=l_cond))
            self._emit(IRInstr(op="LABEL", label=l_cond))
            if stmt.cond is not None:
                cond_val = self._lower_expr(stmt.cond)
                self._emit(IRInstr(op="BR_COND", args=(cond_val,), true_label=l_body, false_label=l_end))
            else:
                self._emit(IRInstr(op="JMP", label=l_body))

            self._emit(IRInstr(op="LABEL", label=l_body))
            self._loop_stack.append((l_upd, l_end))
            self._lower_stmt(stmt.body)
            self._loop_stack.pop()
            self._emit(IRInstr(op="JMP", label=l_upd))

            self._emit(IRInstr(op="LABEL", label=l_upd))
            if stmt.update is not None:
                self._lower_expr(stmt.update)
            self._emit(IRInstr(op="JMP", label=l_cond))
            self._emit(IRInstr(op="LABEL", label=l_end))
        elif isinstance(stmt, BreakStmt):
            _, l_break = self._loop_stack[-1]
            self._emit(IRInstr(op="JMP", label=l_break))
        elif isinstance(stmt, ContinueStmt):
            l_cont, _ = self._loop_stack[-1]
            self._emit(IRInstr(op="JMP", label=l_cont))
        elif isinstance(stmt, ReturnStmt):
            if stmt.value is not None:
                val = self._lower_expr(stmt.value)
                self._emit(IRInstr(op="RET", args=(val,)))
            else:
                self._emit(IRInstr(op="RET"))

    def _unwrap_lvalue(self, expr: Expr) -> VarRef:
        while isinstance(expr, ParenExpr):
            expr = expr.inner
        assert isinstance(expr, VarRef)
        return expr

    def _lower_expr(self, expr: Expr) -> str:
        if isinstance(expr, IntLiteral):
            t = self._new_temp()
            self._emit(IRInstr(op="CONST", dest=t, args=(str(expr.value),)))
            return t

        if isinstance(expr, VarRef):
            slot = self._sym_to_slot[expr.symbol_id]
            t = self._new_temp()
            self._emit(IRInstr(op="LOAD", dest=t, args=(slot,)))
            return t

        if isinstance(expr, ParenExpr):
            return self._lower_expr(expr.inner)

        if isinstance(expr, UnaryExpr):
            val = self._lower_expr(expr.operand)
            if expr.op == "+":
                return val
            t = self._new_temp()
            if expr.op == "-":
                self._emit(IRInstr(op="NEG", dest=t, args=(val,)))
            elif expr.op == "!":
                self._emit(IRInstr(op="NOT", dest=t, args=(val,)))
            return t

        if isinstance(expr, BinaryExpr):
            if expr.op == "&&":
                return self._lower_short_circuit_and(expr.left, expr.right)
            if expr.op == "||":
                return self._lower_short_circuit_or(expr.left, expr.right)

            # Left-to-right evaluation (CM-EXP-006)
            lhs = self._lower_expr(expr.left)
            rhs = self._lower_expr(expr.right)
            op_map = {
                "+": "ADD",
                "-": "SUB",
                "*": "MUL",
                "/": "SDIV",
                "%": "SREM",
                "<": "CMP_LT",
                "<=": "CMP_LE",
                ">": "CMP_GT",
                ">=": "CMP_GE",
                "==": "CMP_EQ",
                "!=": "CMP_NE",
            }
            t = self._new_temp()
            self._emit(IRInstr(op=op_map[expr.op], dest=t, args=(lhs, rhs)))
            return t

        if isinstance(expr, AssignExpr):
            # Evaluate RHS before storing to LHS (CM-EXP-006)
            rhs = self._lower_expr(expr.value)
            var = self._unwrap_lvalue(expr.target)
            slot = self._sym_to_slot[var.symbol_id]
            self._emit(IRInstr(op="STORE", dest=slot, args=(rhs,)))
            return rhs

        if isinstance(expr, CallExpr):
            # Evaluate arguments left-to-right (CM-EXP-006)
            arg_vals = [self._lower_expr(a) for a in expr.args]
            if expr.expr_type == "void":
                self._emit(IRInstr(op="CALL_VOID", args=tuple([expr.callee] + arg_vals)))
                return ""
            t = self._new_temp()
            self._emit(IRInstr(op="CALL", dest=t, args=tuple([expr.callee] + arg_vals)))
            return t

        raise AssertionError(f"unhandled expr {type(expr)}")

    def _lower_short_circuit_and(self, left: Expr, right: Expr) -> str:
        sc_slot = self._new_slot("sc_and", "temp")
        l_rhs = self._new_label("and_rhs")
        l_true = self._new_label("and_true")
        l_false = self._new_label("and_false")
        l_end = self._new_label("and_end")

        lhs = self._lower_expr(left)
        self._emit(IRInstr(op="BR_COND", args=(lhs,), true_label=l_rhs, false_label=l_false))

        self._emit(IRInstr(op="LABEL", label=l_rhs))
        rhs = self._lower_expr(right)
        self._emit(IRInstr(op="BR_COND", args=(rhs,), true_label=l_true, false_label=l_false))

        self._emit(IRInstr(op="LABEL", label=l_true))
        t_one = self._new_temp()
        self._emit(IRInstr(op="CONST", dest=t_one, args=("1",)))
        self._emit(IRInstr(op="STORE", dest=sc_slot, args=(t_one,)))
        self._emit(IRInstr(op="JMP", label=l_end))

        self._emit(IRInstr(op="LABEL", label=l_false))
        t_zero = self._new_temp()
        self._emit(IRInstr(op="CONST", dest=t_zero, args=("0",)))
        self._emit(IRInstr(op="STORE", dest=sc_slot, args=(t_zero,)))
        self._emit(IRInstr(op="JMP", label=l_end))

        self._emit(IRInstr(op="LABEL", label=l_end))
        res = self._new_temp()
        self._emit(IRInstr(op="LOAD", dest=res, args=(sc_slot,)))
        return res

    def _lower_short_circuit_or(self, left: Expr, right: Expr) -> str:
        sc_slot = self._new_slot("sc_or", "temp")
        l_rhs = self._new_label("or_rhs")
        l_true = self._new_label("or_true")
        l_false = self._new_label("or_false")
        l_end = self._new_label("or_end")

        lhs = self._lower_expr(left)
        self._emit(IRInstr(op="BR_COND", args=(lhs,), true_label=l_true, false_label=l_rhs))

        self._emit(IRInstr(op="LABEL", label=l_rhs))
        rhs = self._lower_expr(right)
        self._emit(IRInstr(op="BR_COND", args=(rhs,), true_label=l_true, false_label=l_false))

        self._emit(IRInstr(op="LABEL", label=l_true))
        t_one = self._new_temp()
        self._emit(IRInstr(op="CONST", dest=t_one, args=("1",)))
        self._emit(IRInstr(op="STORE", dest=sc_slot, args=(t_one,)))
        self._emit(IRInstr(op="JMP", label=l_end))

        self._emit(IRInstr(op="LABEL", label=l_false))
        t_zero = self._new_temp()
        self._emit(IRInstr(op="CONST", dest=t_zero, args=("0",)))
        self._emit(IRInstr(op="STORE", dest=sc_slot, args=(t_zero,)))
        self._emit(IRInstr(op="JMP", label=l_end))

        self._emit(IRInstr(op="LABEL", label=l_end))
        res = self._new_temp()
        self._emit(IRInstr(op="LOAD", dest=res, args=(sc_slot,)))
        return res


def dump_ir(module: IRModule) -> str:
    """Deterministic human-readable --dump-ir formatter."""
    lines: List[str] = []
    for fn in module.functions:
        p_str = ", ".join(f"{preg}->{slot}" for preg, slot in fn.params) if fn.params else "void"
        lines.append(f"func {fn.return_type} @{fn.name}({p_str}):")
        if fn.slots:
            slots_str = ", ".join(f"{s.slot_name}({s.origin})" for s in fn.slots)
            lines.append(f"  slots: {slots_str}")
        lines.append("  entry:")
        for ins in fn.instrs:
            if ins.op == "LABEL":
                lines.append(f"  {ins.label}:")
            elif ins.op == "CONST":
                lines.append(f"    {ins.dest} = const {ins.args[0]}")
            elif ins.op == "LOAD":
                lines.append(f"    {ins.dest} = load {ins.args[0]}")
            elif ins.op == "STORE":
                lines.append(f"    store {ins.dest}, {ins.args[0]}")
            elif ins.op == "NEG":
                lines.append(f"    {ins.dest} = neg {ins.args[0]}")
            elif ins.op == "NOT":
                lines.append(f"    {ins.dest} = not {ins.args[0]}")
            elif ins.op in ("ADD", "SUB", "MUL", "SDIV", "SREM", "CMP_LT", "CMP_LE", "CMP_GT", "CMP_GE", "CMP_EQ", "CMP_NE"):
                lines.append(f"    {ins.dest} = {ins.op.lower()} {ins.args[0]}, {ins.args[1]}")
            elif ins.op == "JMP":
                lines.append(f"    jmp {ins.label}")
            elif ins.op == "BR_COND":
                lines.append(f"    br_cond {ins.args[0]}, {ins.true_label}, {ins.false_label}")
            elif ins.op == "CALL":
                callee = ins.args[0]
                cargs = ", ".join(ins.args[1:])
                lines.append(f"    {ins.dest} = call @{callee}({cargs})")
            elif ins.op == "CALL_VOID":
                callee = ins.args[0]
                cargs = ", ".join(ins.args[1:])
                lines.append(f"    call_void @{callee}({cargs})")
            elif ins.op == "RET":
                if ins.args:
                    lines.append(f"    ret {ins.args[0]}")
                else:
                    lines.append("    ret")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
