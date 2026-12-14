"""AST node definitions and deterministic --dump-ast formatter (CM-SYN-002, CM-SYN-003)."""

from dataclasses import dataclass, field
from typing import List, Optional, Union
from .diagnostics import SourceSpan


@dataclass
class ParamDecl:
    name: Optional[str]
    span: SourceSpan
    symbol_id: Optional[int] = None


@dataclass
class FunctionDecl:
    return_type: str  # "int" | "void"
    name: str
    params: List[ParamDecl]
    span: SourceSpan


@dataclass
class FunctionDef:
    return_type: str  # "int" | "void"
    name: str
    params: List[ParamDecl]
    body: "BlockStmt"
    span: SourceSpan


@dataclass
class Program:
    items: List[Union[FunctionDecl, FunctionDef]]
    span: SourceSpan


# --- Statements & Block Items ---

@dataclass
class LocalDecl:
    name: str
    init: Optional["Expr"]
    span: SourceSpan
    symbol_id: Optional[int] = None


@dataclass
class BlockStmt:
    items: List[Union[LocalDecl, "Stmt"]]
    span: SourceSpan


@dataclass
class ExprStmt:
    expr: Optional["Expr"]
    span: SourceSpan


@dataclass
class IfStmt:
    cond: "Expr"
    then_branch: "Stmt"
    else_branch: Optional["Stmt"]
    span: SourceSpan


@dataclass
class WhileStmt:
    cond: "Expr"
    body: "Stmt"
    span: SourceSpan


@dataclass
class ForStmt:
    init: Optional[Union[LocalDecl, "Expr"]]
    cond: Optional["Expr"]
    update: Optional["Expr"]
    body: "Stmt"
    span: SourceSpan


@dataclass
class BreakStmt:
    span: SourceSpan


@dataclass
class ContinueStmt:
    span: SourceSpan


@dataclass
class ReturnStmt:
    value: Optional["Expr"]
    span: SourceSpan


Stmt = Union[BlockStmt, ExprStmt, IfStmt, WhileStmt, ForStmt, BreakStmt, ContinueStmt, ReturnStmt]


# --- Expressions ---

@dataclass
class IntLiteral:
    value: int
    span: SourceSpan
    expr_type: str = "int"
    is_lvalue: bool = False


@dataclass
class VarRef:
    name: str
    span: SourceSpan
    symbol_id: Optional[int] = None
    expr_type: str = "int"
    is_lvalue: bool = True


@dataclass
class ParenExpr:
    inner: "Expr"
    span: SourceSpan
    expr_type: str = "int"
    is_lvalue: bool = False


@dataclass
class UnaryExpr:
    op: str  # "+", "-", "!"
    operand: "Expr"
    span: SourceSpan
    expr_type: str = "int"
    is_lvalue: bool = False


@dataclass
class BinaryExpr:
    op: str  # +, -, *, /, %, <, <=, >, >=, ==, !=, &&, ||
    left: "Expr"
    right: "Expr"
    span: SourceSpan
    expr_type: str = "int"
    is_lvalue: bool = False


@dataclass
class AssignExpr:
    target: "Expr"
    value: "Expr"
    span: SourceSpan
    expr_type: str = "int"
    is_lvalue: bool = False


@dataclass
class CallExpr:
    callee: str
    args: List["Expr"]
    span: SourceSpan
    expr_type: str = "int"
    is_lvalue: bool = False


Expr = Union[IntLiteral, VarRef, ParenExpr, UnaryExpr, BinaryExpr, AssignExpr, CallExpr]


def dump_ast(program: Program) -> str:
    """Deterministic human-readable AST dump preserving spans, precedence, and parenthesization."""
    lines: List[str] = []

    def emit(indent: int, text: str) -> None:
        lines.append(f"{'  ' * indent}{text}")

    def fmt_expr(e: Expr, indent: int) -> None:
        sp = e.span.format_span()
        if isinstance(e, IntLiteral):
            emit(indent, f"IntLiteral({e.value}) [{sp}]")
        elif isinstance(e, VarRef):
            emit(indent, f"VarRef({e.name}) [{sp}]")
        elif isinstance(e, ParenExpr):
            emit(indent, f"Paren [{sp}]")
            fmt_expr(e.inner, indent + 1)
        elif isinstance(e, UnaryExpr):
            emit(indent, f"Unary({e.op}) [{sp}]")
            fmt_expr(e.operand, indent + 1)
        elif isinstance(e, BinaryExpr):
            emit(indent, f"Binary({e.op}) [{sp}]")
            fmt_expr(e.left, indent + 1)
            fmt_expr(e.right, indent + 1)
        elif isinstance(e, AssignExpr):
            emit(indent, f"Assign(=) [{sp}]")
            fmt_expr(e.target, indent + 1)
            fmt_expr(e.value, indent + 1)
        elif isinstance(e, CallExpr):
            emit(indent, f"Call({e.callee}) [{sp}]")
            for arg in e.args:
                fmt_expr(arg, indent + 1)

    def fmt_stmt(s: Union[LocalDecl, Stmt], indent: int) -> None:
        sp = s.span.format_span()
        if isinstance(s, LocalDecl):
            emit(indent, f"LocalDecl(int {s.name}) [{sp}]")
            if s.init is not None:
                fmt_expr(s.init, indent + 1)
        elif isinstance(s, BlockStmt):
            emit(indent, f"Block [{sp}]")
            for item in s.items:
                fmt_stmt(item, indent + 1)
        elif isinstance(s, ExprStmt):
            if s.expr is None:
                emit(indent, f"EmptyStmt [{sp}]")
            else:
                emit(indent, f"ExprStmt [{sp}]")
                fmt_expr(s.expr, indent + 1)
        elif isinstance(s, IfStmt):
            emit(indent, f"IfStmt [{sp}]")
            emit(indent + 1, "Cond:")
            fmt_expr(s.cond, indent + 2)
            emit(indent + 1, "Then:")
            fmt_stmt(s.then_branch, indent + 2)
            if s.else_branch is not None:
                emit(indent + 1, "Else:")
                fmt_stmt(s.else_branch, indent + 2)
        elif isinstance(s, WhileStmt):
            emit(indent, f"WhileStmt [{sp}]")
            emit(indent + 1, "Cond:")
            fmt_expr(s.cond, indent + 2)
            emit(indent + 1, "Body:")
            fmt_stmt(s.body, indent + 2)
        elif isinstance(s, ForStmt):
            emit(indent, f"ForStmt [{sp}]")
            if s.init is not None:
                emit(indent + 1, "Init:")
                if isinstance(s.init, LocalDecl):
                    fmt_stmt(s.init, indent + 2)
                else:
                    fmt_expr(s.init, indent + 2)
            if s.cond is not None:
                emit(indent + 1, "Cond:")
                fmt_expr(s.cond, indent + 2)
            if s.update is not None:
                emit(indent + 1, "Update:")
                fmt_expr(s.update, indent + 2)
            emit(indent + 1, "Body:")
            fmt_stmt(s.body, indent + 2)
        elif isinstance(s, BreakStmt):
            emit(indent, f"BreakStmt [{sp}]")
        elif isinstance(s, ContinueStmt):
            emit(indent, f"ContinueStmt [{sp}]")
        elif isinstance(s, ReturnStmt):
            emit(indent, f"ReturnStmt [{sp}]")
            if s.value is not None:
                fmt_expr(s.value, indent + 1)

    emit(0, f"Program [{program.span.format_span()}]")
    for item in program.items:
        sp = item.span.format_span()
        params_str = ", ".join(
            f"int {p.name}" if p.name else "int" for p in item.params
        ) if item.params else "void"
        if isinstance(item, FunctionDecl):
            emit(1, f"FunctionDecl({item.return_type} {item.name}({params_str})) [{sp}]")
        else:
            emit(1, f"FunctionDef({item.return_type} {item.name}({params_str})) [{sp}]")
            fmt_stmt(item.body, 2)

    return "\n".join(lines)
