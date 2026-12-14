"""Semantic analyzer and symbol table for C Minor (CM-SEM-001 through CM-SEM-007)."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Union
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
    FunctionDecl,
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
from .diagnostics import (
    CALL_ERROR,
    CONTROL_FLOW_ERROR,
    DiagnosticEngine,
    LIMIT_ERROR,
    NAME_ERROR,
    RETURN_ERROR,
    SourceSpan,
    TYPE_ERROR,
)

MAX_PARAMS = 6


@dataclass
class Symbol:
    symbol_id: int
    name: str
    kind: str  # "function" | "param" | "local"
    sym_type: str  # "int" | "void" (return type for function)
    scope_id: int
    span: SourceSpan
    param_types: Optional[List[str]] = None
    defined: bool = False
    def_span: Optional[SourceSpan] = None


@dataclass
class ResolutionRecord:
    use_span: SourceSpan
    name: str
    target_symbol_id: int
    target_kind: str


@dataclass
class ScopeRecord:
    scope_id: int
    kind: str  # "file" | "function" | "block" | "for"
    parent_id: Optional[int]
    label: str


class SemanticAnalyzer:
    """Two-pass / sequential semantic analyzer with lexical scope stack."""

    def __init__(self, diags: DiagnosticEngine) -> None:
        self.diags = diags
        self.symbols: List[Symbol] = []
        self.scopes: List[ScopeRecord] = []
        self.resolutions: List[ResolutionRecord] = []

        self._next_sym_id = 0
        self._next_scope_id = 0
        self._scope_stack: List[Tuple[int, Dict[str, Symbol]]] = []
        self._functions: Dict[str, Symbol] = {}
        self._visible_functions: set = set()
        self._current_func: Optional[Symbol] = None
        self._loop_depth = 0

    def _push_scope(self, kind: str, label: str) -> int:
        parent_id = self._scope_stack[-1][0] if self._scope_stack else None
        sid = self._next_scope_id
        self._next_scope_id += 1
        self.scopes.append(ScopeRecord(scope_id=sid, kind=kind, parent_id=parent_id, label=label))
        self._scope_stack.append((sid, {}))
        return sid

    def _pop_scope(self) -> None:
        self._scope_stack.pop()

    def _add_symbol(
        self,
        name: str,
        kind: str,
        sym_type: str,
        span: SourceSpan,
        param_types: Optional[List[str]] = None,
        defined: bool = False,
        def_span: Optional[SourceSpan] = None,
    ) -> Symbol:
        scope_id = self._scope_stack[-1][0]
        sym = Symbol(
            symbol_id=self._next_sym_id,
            name=name,
            kind=kind,
            sym_type=sym_type,
            scope_id=scope_id,
            span=span,
            param_types=param_types,
            defined=defined,
            def_span=def_span,
        )
        self._next_sym_id += 1
        self.symbols.append(sym)
        self._scope_stack[-1][1][name] = sym
        return sym

    def _lookup_var(self, name: str) -> Optional[Symbol]:
        for _, table in reversed(self._scope_stack):
            if name in table:
                return table[name]
        return None

    def analyze(self, program: Program) -> None:
        file_scope_id = self._push_scope("file", "<file>")

        if not program.items:
            self.diags.report(
                NAME_ERROR,
                "compilation unit must contain at least one function and 'int main(void)'",
                program.span,
            )
            self._pop_scope()
            return

        for item in program.items:
            if isinstance(item, FunctionDecl):
                self._handle_function_decl(item)
            else:
                self._handle_function_def(item)

        # Verify all declared functions have definitions, and check main(void)
        for fname, fsym in self._functions.items():
            if not fsym.defined:
                self.diags.report(
                    NAME_ERROR,
                    f"declared function '{fname}' has no definition in this file",
                    fsym.span,
                )

        main_sym = self._functions.get("main")
        if main_sym is None or not main_sym.defined:
            self.diags.report(
                NAME_ERROR,
                "program must define 'int main(void)'",
                program.span,
            )
        else:
            if main_sym.sym_type != "int" or len(main_sym.param_types or []) != 0:
                self.diags.report(
                    TYPE_ERROR,
                    "'main' must have signature 'int main(void)'",
                    main_sym.def_span or main_sym.span,
                )

        self._pop_scope()

    def _check_param_limit(self, count: int, name: str, span: SourceSpan) -> None:
        if count > MAX_PARAMS:
            self.diags.report(
                LIMIT_ERROR,
                f"function '{name}' has {count} parameters, exceeding maximum of {MAX_PARAMS}",
                span,
            )

    def _handle_function_decl(self, decl: FunctionDecl) -> None:
        self._check_param_limit(len(decl.params), decl.name, decl.span)
        param_types = ["int"] * len(decl.params)
        existing = self._functions.get(decl.name)
        if existing is not None:
            if existing.sym_type != decl.return_type or existing.param_types != param_types:
                self.diags.report(
                    TYPE_ERROR,
                    f"conflicting declaration for function '{decl.name}'",
                    decl.span,
                    related_span=existing.span,
                    related_message="previous declaration here",
                )
        else:
            sym = self._add_symbol(
                name=decl.name,
                kind="function",
                sym_type=decl.return_type,
                span=decl.span,
                param_types=param_types,
                defined=False,
            )
            self._functions[decl.name] = sym
        self._visible_functions.add(decl.name)

    def _handle_function_def(self, fdef: FunctionDef) -> None:
        self._check_param_limit(len(fdef.params), fdef.name, fdef.span)
        param_types = ["int"] * len(fdef.params)
        existing = self._functions.get(fdef.name)
        if existing is not None:
            if existing.defined:
                self.diags.report(
                    NAME_ERROR,
                    f"redefinition of function '{fdef.name}'",
                    fdef.span,
                    related_span=existing.def_span or existing.span,
                    related_message="previous definition here",
                )
                return
            if existing.sym_type != fdef.return_type or existing.param_types != param_types:
                self.diags.report(
                    TYPE_ERROR,
                    f"function definition '{fdef.name}' does not match prior prototype",
                    fdef.span,
                    related_span=existing.span,
                    related_message="previous prototype here",
                )
            existing.defined = True
            existing.def_span = fdef.span
            fsym = existing
        else:
            fsym = self._add_symbol(
                name=fdef.name,
                kind="function",
                sym_type=fdef.return_type,
                span=fdef.span,
                param_types=param_types,
                defined=True,
                def_span=fdef.span,
            )
            self._functions[fdef.name] = fsym

        # Function is visible inside its own body for direct/mutual recursion
        self._visible_functions.add(fdef.name)

        prev_func = self._current_func
        self._current_func = fsym
        self._push_scope("function", f"fn:{fdef.name}")

        for p in fdef.params:
            if p.name is None:
                continue
            cur_table = self._scope_stack[-1][1]
            if p.name in cur_table:
                self.diags.report(
                    NAME_ERROR,
                    f"duplicate parameter name '{p.name}' in function '{fdef.name}'",
                    p.span,
                    related_span=cur_table[p.name].span,
                    related_message="previous parameter declaration here",
                )
            else:
                psym = self._add_symbol(p.name, "param", "int", p.span)
                p.symbol_id = psym.symbol_id

        # Analyze body items directly in function scope (so locals in top-level block cannot redeclare params)
        for item in fdef.body.items:
            if isinstance(item, LocalDecl):
                self._check_local_decl(item)
            else:
                self._check_stmt(item)

        # CM-STM-006: every int function must end with an explicit top-level return <int-expr>;
        if fdef.return_type == "int":
            if not fdef.body.items or not isinstance(fdef.body.items[-1], ReturnStmt) or fdef.body.items[-1].value is None:
                self.diags.report(
                    RETURN_ERROR,
                    f"int function '{fdef.name}' must end with an explicit top-level 'return <expr>;' statement",
                    fdef.body.span,
                )

        self._pop_scope()
        self._current_func = prev_func

    def _check_local_decl(self, decl: LocalDecl) -> None:
        if decl.init is not None:
            self._check_expr(decl.init)
            if decl.init.expr_type != "int":
                self.diags.report(
                    TYPE_ERROR,
                    f"cannot initialize 'int' variable '{decl.name}' with 'void' expression",
                    decl.init.span,
                )

        cur_table = self._scope_stack[-1][1]
        if decl.name in cur_table:
            self.diags.report(
                NAME_ERROR,
                f"redeclaration of '{decl.name}' in the same scope",
                decl.span,
                related_span=cur_table[decl.name].span,
                related_message="previous declaration here",
            )
        else:
            sym = self._add_symbol(decl.name, "local", "int", decl.span)
            decl.symbol_id = sym.symbol_id

    def _check_block(self, block: BlockStmt, label: str = "block") -> None:
        self._push_scope("block", label)
        for item in block.items:
            if isinstance(item, LocalDecl):
                self._check_local_decl(item)
            else:
                self._check_stmt(item)
        self._pop_scope()

    def _check_stmt(self, stmt: Stmt) -> None:
        if isinstance(stmt, BlockStmt):
            self._check_block(stmt)
        elif isinstance(stmt, ExprStmt):
            if stmt.expr is not None:
                self._check_expr(stmt.expr)
        elif isinstance(stmt, IfStmt):
            self._check_expr(stmt.cond)
            if stmt.cond.expr_type != "int":
                self.diags.report(TYPE_ERROR, "if condition must have type 'int'", stmt.cond.span)
            self._check_stmt(stmt.then_branch)
            if stmt.else_branch is not None:
                self._check_stmt(stmt.else_branch)
        elif isinstance(stmt, WhileStmt):
            self._check_expr(stmt.cond)
            if stmt.cond.expr_type != "int":
                self.diags.report(TYPE_ERROR, "while condition must have type 'int'", stmt.cond.span)
            self._loop_depth += 1
            self._check_stmt(stmt.body)
            self._loop_depth -= 1
        elif isinstance(stmt, ForStmt):
            self._push_scope("for", "for")
            if stmt.init is not None:
                if isinstance(stmt.init, LocalDecl):
                    self._check_local_decl(stmt.init)
                else:
                    self._check_expr(stmt.init)
            if stmt.cond is not None:
                self._check_expr(stmt.cond)
                if stmt.cond.expr_type != "int":
                    self.diags.report(TYPE_ERROR, "for condition must have type 'int'", stmt.cond.span)
            if stmt.update is not None:
                self._check_expr(stmt.update)
            self._loop_depth += 1
            self._check_stmt(stmt.body)
            self._loop_depth -= 1
            self._pop_scope()
        elif isinstance(stmt, BreakStmt):
            if self._loop_depth <= 0:
                self.diags.report(CONTROL_FLOW_ERROR, "'break' statement not within a loop", stmt.span)
        elif isinstance(stmt, ContinueStmt):
            if self._loop_depth <= 0:
                self.diags.report(CONTROL_FLOW_ERROR, "'continue' statement not within a loop", stmt.span)
        elif isinstance(stmt, ReturnStmt):
            assert self._current_func is not None
            if self._current_func.sym_type == "void":
                if stmt.value is not None:
                    self._check_expr(stmt.value)
                    self.diags.report(
                        RETURN_ERROR,
                        f"void function '{self._current_func.name}' cannot return a value",
                        stmt.span,
                    )
            else:
                if stmt.value is None:
                    self.diags.report(
                        RETURN_ERROR,
                        f"int function '{self._current_func.name}' must return an int value",
                        stmt.span,
                    )
                else:
                    self._check_expr(stmt.value)
                    if stmt.value.expr_type != "int":
                        self.diags.report(
                            RETURN_ERROR,
                            "return expression must have type 'int'",
                            stmt.value.span,
                        )

    def _check_expr(self, expr: Expr) -> None:
        if isinstance(expr, IntLiteral):
            expr.expr_type = "int"
            expr.is_lvalue = False
        elif isinstance(expr, VarRef):
            sym = self._lookup_var(expr.name)
            if sym is None:
                self.diags.report(NAME_ERROR, f"undeclared identifier '{expr.name}'", expr.span)
                expr.expr_type = "int"
                expr.is_lvalue = False
                return
            if sym.kind == "function":
                self.diags.report(
                    TYPE_ERROR,
                    f"function '{expr.name}' cannot be used as a variable or value",
                    expr.span,
                    related_span=sym.span,
                    related_message="declared as function here",
                )
                expr.expr_type = "int"
                expr.is_lvalue = False
                return
            expr.symbol_id = sym.symbol_id
            expr.expr_type = "int"
            expr.is_lvalue = True
            self.resolutions.append(ResolutionRecord(expr.span, expr.name, sym.symbol_id, sym.kind))
        elif isinstance(expr, ParenExpr):
            self._check_expr(expr.inner)
            expr.expr_type = expr.inner.expr_type
            expr.is_lvalue = expr.inner.is_lvalue
        elif isinstance(expr, UnaryExpr):
            self._check_expr(expr.operand)
            if expr.operand.expr_type != "int":
                self.diags.report(
                    TYPE_ERROR,
                    f"unary operator '{expr.op}' requires an 'int' operand",
                    expr.span,
                )
            expr.expr_type = "int"
            expr.is_lvalue = False
        elif isinstance(expr, BinaryExpr):
            self._check_expr(expr.left)
            self._check_expr(expr.right)
            if expr.left.expr_type != "int" or expr.right.expr_type != "int":
                self.diags.report(
                    TYPE_ERROR,
                    f"binary operator '{expr.op}' requires 'int' operands",
                    expr.span,
                )
            expr.expr_type = "int"
            expr.is_lvalue = False
        elif isinstance(expr, AssignExpr):
            self._check_expr(expr.target)
            self._check_expr(expr.value)
            if not expr.target.is_lvalue:
                self.diags.report(
                    TYPE_ERROR,
                    "left-hand side of assignment must be a modifiable int identifier",
                    expr.target.span,
                )
            if expr.value.expr_type != "int":
                self.diags.report(
                    TYPE_ERROR,
                    "cannot assign 'void' value to 'int' variable",
                    expr.value.span,
                )
            expr.expr_type = "int"
            expr.is_lvalue = False
        elif isinstance(expr, CallExpr):
            # Check if shadowed by local variable/param
            local_sym = None
            for _, table in reversed(self._scope_stack[1:]):  # skip file scope
                if expr.callee in table:
                    local_sym = table[expr.callee]
                    break
            if local_sym is not None:
                self.diags.report(
                    CALL_ERROR,
                    f"called object '{expr.callee}' is a variable, not a function",
                    expr.span,
                    related_span=local_sym.span,
                    related_message="variable declared here",
                )
                for a in expr.args:
                    self._check_expr(a)
                expr.expr_type = "int"
                expr.is_lvalue = False
                return

            fsym = self._functions.get(expr.callee)
            if fsym is None or expr.callee not in self._visible_functions:
                self.diags.report(
                    NAME_ERROR,
                    f"call to undeclared function '{expr.callee}'",
                    expr.span,
                )
                for a in expr.args:
                    self._check_expr(a)
                expr.expr_type = "int"
                expr.is_lvalue = False
                return

            self.resolutions.append(ResolutionRecord(expr.span, expr.callee, fsym.symbol_id, "function"))
            expected = len(fsym.param_types or [])
            if len(expr.args) != expected:
                self.diags.report(
                    CALL_ERROR,
                    f"function '{expr.callee}' expects {expected} argument(s), got {len(expr.args)}",
                    expr.span,
                    related_span=fsym.span,
                    related_message="function declared here",
                )
            for a in expr.args:
                self._check_expr(a)
                if a.expr_type != "int":
                    self.diags.report(
                        TYPE_ERROR,
                        f"argument to '{expr.callee}' must have type 'int'",
                        a.span,
                    )
            expr.expr_type = fsym.sym_type
            expr.is_lvalue = False

    def dump_symbols(self) -> str:
        """Deterministic --dump-symbols output (CM-SEM-006)."""
        lines: List[str] = ["Scopes:"]
        for sc in self.scopes:
            parent_str = str(sc.parent_id) if sc.parent_id is not None else "none"
            lines.append(f"  scope#{sc.scope_id} kind={sc.kind} parent={parent_str} label={sc.label}")

        lines.append("Symbols:")
        for sym in self.symbols:
            sig = ""
            if sym.kind == "function":
                ptypes = ", ".join(sym.param_types or []) if sym.param_types else "void"
                sig = f" sig=({ptypes})->{sym.sym_type} defined={sym.defined}"
            lines.append(
                f"  sym#{sym.symbol_id} name={sym.name} kind={sym.kind} type={sym.sym_type} "
                f"scope={sym.scope_id} loc={sym.span.format_short()}{sig}"
            )

        lines.append("Resolutions:")
        for res in self.resolutions:
            lines.append(
                f"  {res.use_span.format_short()} '{res.name}' -> sym#{res.target_symbol_id} ({res.target_kind})"
            )
        return "\n".join(lines)
