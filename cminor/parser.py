"""Recursive-descent parser for C Minor (Appendix A EBNF, CM-SYN-001 through CM-SYN-005)."""

from typing import List, Optional, Union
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
    ParamDecl,
    ParenExpr,
    Program,
    ReturnStmt,
    Stmt,
    UnaryExpr,
    VarRef,
    WhileStmt,
)
from .diagnostics import (
    DiagnosticEngine,
    LIMIT_ERROR,
    SYNTAX_ERROR,
    SourceSpan,
    UNSUPPORTED_FEATURE,
)
from .lexer import Token

MAX_NESTING_DEPTH = 256


class _ParseBailout(Exception):
    pass


class Parser:
    """Recursive-descent parser following Appendix A grammar."""

    def __init__(self, tokens: List[Token], diags: DiagnosticEngine) -> None:
        self.tokens = tokens
        self.diags = diags
        self.pos = 0
        self.expr_depth = 0
        self.block_depth = 0

    def _cur(self) -> Token:
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return self.tokens[-1]

    def _peek(self, offset: int = 1) -> Token:
        idx = self.pos + offset
        if idx < len(self.tokens):
            return self.tokens[idx]
        return self.tokens[-1]

    def _at_eof(self) -> bool:
        return self._cur().kind == "EOF"

    def _advance(self) -> Token:
        tok = self._cur()
        if not self._at_eof():
            self.pos += 1
        return tok

    def _match(self, *kinds: str) -> Optional[Token]:
        if self._cur().kind in kinds:
            return self._advance()
        return None

    def _expect(self, kind: str, message: str) -> Token:
        if self._cur().kind == kind:
            return self._advance()
        tok = self._cur()
        self.diags.report(SYNTAX_ERROR, f"{message} (got '{tok.lexeme or tok.kind}')", tok.span)
        raise _ParseBailout()

    def _merge_span(self, start: SourceSpan, end: SourceSpan) -> SourceSpan:
        return SourceSpan(start.file, start.line, start.col, end.end_line, end.end_col)

    def _sync_toplevel(self) -> None:
        while not self._at_eof():
            if self._cur().kind in ("KW_INT", "KW_VOID"):
                return
            if self._cur().kind == "SEMI":
                self._advance()
                return
            if self._cur().kind == "RBRACE":
                self._advance()
                return
            self._advance()

    def _sync_stmt(self) -> None:
        while not self._at_eof():
            if self._cur().kind == "SEMI":
                self._advance()
                return
            if self._cur().kind == "RBRACE":
                return
            if self._cur().kind in ("KW_IF", "KW_WHILE", "KW_FOR", "KW_RETURN", "KW_BREAK", "KW_CONTINUE", "KW_INT", "LBRACE"):
                return
            self._advance()

    def parse(self) -> Program:
        start_span = self._cur().span
        items: List[Union[FunctionDecl, FunctionDef]] = []
        while not self._at_eof():
            try:
                item = self._parse_external()
                if item is not None:
                    items.append(item)
            except _ParseBailout:
                self._sync_toplevel()
        end_span = items[-1].span if items else start_span
        return Program(items=items, span=self._merge_span(start_span, end_span))

    def _parse_external(self) -> Optional[Union[FunctionDecl, FunctionDef]]:
        tok = self._cur()
        if tok.kind not in ("KW_INT", "KW_VOID"):
            self.diags.report(
                SYNTAX_ERROR,
                f"expected 'int' or 'void' at top level (got '{tok.lexeme or tok.kind}')",
                tok.span,
            )
            raise _ParseBailout()

        ret_tok = self._advance()
        ret_type = ret_tok.lexeme

        if self._cur().kind == "STAR":
            self.diags.report(
                UNSUPPORTED_FEATURE,
                "pointer return types are not supported in C Minor",
                self._cur().span,
            )
            raise _ParseBailout()

        name_tok = self._expect("IDENT", "expected function name")

        # Check for disallowed global variable declaration
        if self._cur().kind in ("SEMI", "ASSIGN", "COMMA"):
            self.diags.report(
                UNSUPPORTED_FEATURE,
                f"global variable declaration '{name_tok.lexeme}' is not supported in C Minor",
                self._merge_span(ret_tok.span, self._cur().span),
            )
            while not self._at_eof() and self._cur().kind != "SEMI":
                self._advance()
            if self._cur().kind == "SEMI":
                self._advance()
            return None

        self._expect("LPAREN", "expected '(' after function name")

        # Parse parameter list: "void" or param { "," param }
        if self._cur().kind == "RPAREN":
            self.diags.report(
                SYNTAX_ERROR,
                f"empty parameter list in declaration/definition of '{name_tok.lexeme}' must use '(void)'",
                self._cur().span,
            )
            self._advance()
            params: List[ParamDecl] = []
        elif self._cur().kind == "KW_VOID":
            void_tok = self._advance()
            if self._cur().kind != "RPAREN":
                self.diags.report(
                    SYNTAX_ERROR,
                    "expected ')' after 'void' parameter marker",
                    self._cur().span,
                )
                raise _ParseBailout()
            self._advance()
            params = []
        else:
            params = self._parse_param_list()
            self._expect("RPAREN", "expected ')' after parameter list")

        if self._cur().kind == "SEMI":
            semi_tok = self._advance()
            return FunctionDecl(
                return_type=ret_type,
                name=name_tok.lexeme,
                params=params,
                span=self._merge_span(ret_tok.span, semi_tok.span),
            )

        if self._cur().kind == "LBRACE":
            for p in params:
                if p.name is None:
                    self.diags.report(
                        SYNTAX_ERROR,
                        "parameter name is required in function definition",
                        p.span,
                    )
            body = self._parse_block()
            return FunctionDef(
                return_type=ret_type,
                name=name_tok.lexeme,
                params=params,
                body=body,
                span=self._merge_span(ret_tok.span, body.span),
            )

        self.diags.report(
            SYNTAX_ERROR,
            f"expected ';' or '{{' after function header (got '{self._cur().lexeme or self._cur().kind}')",
            self._cur().span,
        )
        raise _ParseBailout()

    def _parse_param_list(self) -> List[ParamDecl]:
        params: List[ParamDecl] = []
        while True:
            if self._cur().kind != "KW_INT":
                if self._cur().kind == "KW_VOID":
                    self.diags.report(
                        SYNTAX_ERROR,
                        "'void' cannot appear as a parameter type in a non-empty parameter list",
                        self._cur().span,
                    )
                else:
                    self.diags.report(
                        SYNTAX_ERROR,
                        f"expected 'int' parameter type (got '{self._cur().lexeme or self._cur().kind}')",
                        self._cur().span,
                    )
                raise _ParseBailout()
            int_tok = self._advance()
            if self._cur().kind == "STAR":
                self.diags.report(
                    UNSUPPORTED_FEATURE,
                    "pointer parameters are not supported in C Minor",
                    self._cur().span,
                )
                raise _ParseBailout()
            p_name: Optional[str] = None
            end_span = int_tok.span
            if self._cur().kind == "IDENT":
                id_tok = self._advance()
                p_name = id_tok.lexeme
                end_span = id_tok.span
            params.append(ParamDecl(name=p_name, span=self._merge_span(int_tok.span, end_span)))
            if self._cur().kind == "COMMA":
                self._advance()
                continue
            break
        return params

    def _parse_block(self) -> BlockStmt:
        lbrace = self._expect("LBRACE", "expected '{'")
        self.block_depth += 1
        if self.block_depth > MAX_NESTING_DEPTH:
            self.diags.report(
                LIMIT_ERROR,
                f"block nesting depth exceeds limit ({MAX_NESTING_DEPTH})",
                lbrace.span,
            )
            self.block_depth -= 1
            raise _ParseBailout()

        items: List[Union[LocalDecl, Stmt]] = []
        try:
            while not self._at_eof() and self._cur().kind != "RBRACE":
                try:
                    if self._cur().kind == "KW_INT":
                        items.append(self._parse_local_decl())
                    elif self._cur().kind == "KW_VOID":
                        self.diags.report(
                            SYNTAX_ERROR,
                            "variables cannot have type 'void'",
                            self._cur().span,
                        )
                        raise _ParseBailout()
                    else:
                        items.append(self._parse_statement())
                except _ParseBailout:
                    self._sync_stmt()
            rbrace = self._expect("RBRACE", "expected '}'")
        finally:
            self.block_depth -= 1
        return BlockStmt(items=items, span=self._merge_span(lbrace.span, rbrace.span))

    def _parse_local_decl(self) -> LocalDecl:
        int_tok = self._expect("KW_INT", "expected 'int'")
        if self._cur().kind == "STAR":
            self.diags.report(
                UNSUPPORTED_FEATURE,
                "pointer declarations are not supported in C Minor",
                self._cur().span,
            )
            raise _ParseBailout()
        name_tok = self._expect("IDENT", "expected variable name")
        if self._cur().kind == "COMMA":
            self.diags.report(
                UNSUPPORTED_FEATURE,
                "multiple declarators in a single declaration are not supported in C Minor",
                self._cur().span,
            )
            raise _ParseBailout()
        init_expr: Optional[Expr] = None
        if self._match("ASSIGN"):
            init_expr = self._parse_assignment()
        if self._cur().kind == "COMMA":
            self.diags.report(
                UNSUPPORTED_FEATURE,
                "multiple declarators in a single declaration are not supported in C Minor",
                self._cur().span,
            )
            raise _ParseBailout()
        semi = self._expect("SEMI", "expected ';' after local declaration")
        return LocalDecl(
            name=name_tok.lexeme,
            init=init_expr,
            span=self._merge_span(int_tok.span, semi.span),
        )

    def _parse_statement(self) -> Stmt:
        tok = self._cur()
        if tok.kind == "LBRACE":
            return self._parse_block()
        if tok.kind == "KW_IF":
            return self._parse_if()
        if tok.kind == "KW_WHILE":
            return self._parse_while()
        if tok.kind == "KW_FOR":
            return self._parse_for()
        if tok.kind == "KW_BREAK":
            b_tok = self._advance()
            semi = self._expect("SEMI", "expected ';' after 'break'")
            return BreakStmt(span=self._merge_span(b_tok.span, semi.span))
        if tok.kind == "KW_CONTINUE":
            c_tok = self._advance()
            semi = self._expect("SEMI", "expected ';' after 'continue'")
            return ContinueStmt(span=self._merge_span(c_tok.span, semi.span))
        if tok.kind == "KW_RETURN":
            r_tok = self._advance()
            val: Optional[Expr] = None
            if self._cur().kind != "SEMI":
                val = self._parse_assignment()
            semi = self._expect("SEMI", "expected ';' after 'return'")
            return ReturnStmt(value=val, span=self._merge_span(r_tok.span, semi.span))
        if tok.kind == "KW_INT":
            self.diags.report(
                SYNTAX_ERROR,
                "bare unbraced declaration is not allowed where a statement is expected",
                tok.span,
            )
            raise _ParseBailout()
        if tok.kind == "SEMI":
            semi = self._advance()
            return ExprStmt(expr=None, span=semi.span)
        expr = self._parse_assignment()
        semi = self._expect("SEMI", "expected ';' after expression")
        return ExprStmt(expr=expr, span=self._merge_span(expr.span, semi.span))

    def _parse_if(self) -> IfStmt:
        if_tok = self._advance()
        self._expect("LPAREN", "expected '(' after 'if'")
        cond = self._parse_assignment()
        self._expect("RPAREN", "expected ')' after if condition")
        then_branch = self._parse_statement()
        else_branch: Optional[Stmt] = None
        end_span = then_branch.span
        if self._match("KW_ELSE"):
            else_branch = self._parse_statement()
            end_span = else_branch.span
        return IfStmt(
            cond=cond,
            then_branch=then_branch,
            else_branch=else_branch,
            span=self._merge_span(if_tok.span, end_span),
        )

    def _parse_while(self) -> WhileStmt:
        w_tok = self._advance()
        self._expect("LPAREN", "expected '(' after 'while'")
        cond = self._parse_assignment()
        self._expect("RPAREN", "expected ')' after while condition")
        body = self._parse_statement()
        return WhileStmt(cond=cond, body=body, span=self._merge_span(w_tok.span, body.span))

    def _parse_for(self) -> ForStmt:
        f_tok = self._advance()
        self._expect("LPAREN", "expected '(' after 'for'")

        init: Optional[Union[LocalDecl, Expr]] = None
        if self._cur().kind == "KW_INT":
            init = self._parse_local_decl()
        elif self._cur().kind == "SEMI":
            self._advance()
        else:
            init = self._parse_assignment()
            self._expect("SEMI", "expected ';' after for initializer")

        cond: Optional[Expr] = None
        if self._cur().kind != "SEMI":
            cond = self._parse_assignment()
        self._expect("SEMI", "expected ';' after for condition")

        update: Optional[Expr] = None
        if self._cur().kind != "RPAREN":
            update = self._parse_assignment()
        self._expect("RPAREN", "expected ')' after for clauses")

        body = self._parse_statement()
        return ForStmt(
            init=init,
            cond=cond,
            update=update,
            body=body,
            span=self._merge_span(f_tok.span, body.span),
        )

    # --- Expressions (Appendix A.2) ---

    def _enter_expr(self, span: SourceSpan) -> None:
        self.expr_depth += 1
        if self.expr_depth > MAX_NESTING_DEPTH:
            self.diags.report(
                LIMIT_ERROR,
                f"expression nesting depth exceeds limit ({MAX_NESTING_DEPTH})",
                span,
            )
            raise _ParseBailout()

    def _exit_expr(self) -> None:
        self.expr_depth -= 1

    def _parse_assignment(self) -> Expr:
        self._enter_expr(self._cur().span)
        try:
            left = self._parse_logical_or()
            if self._match("ASSIGN"):
                right = self._parse_assignment()
                return AssignExpr(
                    target=left,
                    value=right,
                    span=self._merge_span(left.span, right.span),
                )
            return left
        finally:
            self._exit_expr()

    def _parse_logical_or(self) -> Expr:
        expr = self._parse_logical_and()
        while self._match("OR"):
            right = self._parse_logical_and()
            expr = BinaryExpr(op="||", left=expr, right=right, span=self._merge_span(expr.span, right.span))
        return expr

    def _parse_logical_and(self) -> Expr:
        expr = self._parse_equality()
        while self._match("AND"):
            right = self._parse_equality()
            expr = BinaryExpr(op="&&", left=expr, right=right, span=self._merge_span(expr.span, right.span))
        return expr

    def _parse_equality(self) -> Expr:
        expr = self._parse_relational()
        while self._cur().kind in ("EQ", "NE"):
            op_tok = self._advance()
            right = self._parse_relational()
            expr = BinaryExpr(op=op_tok.lexeme, left=expr, right=right, span=self._merge_span(expr.span, right.span))
        return expr

    def _parse_relational(self) -> Expr:
        expr = self._parse_additive()
        while self._cur().kind in ("LT", "LE", "GT", "GE"):
            op_tok = self._advance()
            right = self._parse_additive()
            expr = BinaryExpr(op=op_tok.lexeme, left=expr, right=right, span=self._merge_span(expr.span, right.span))
        return expr

    def _parse_additive(self) -> Expr:
        expr = self._parse_multiplicative()
        while self._cur().kind in ("PLUS", "MINUS"):
            op_tok = self._advance()
            right = self._parse_multiplicative()
            expr = BinaryExpr(op=op_tok.lexeme, left=expr, right=right, span=self._merge_span(expr.span, right.span))
        return expr

    def _parse_multiplicative(self) -> Expr:
        expr = self._parse_unary()
        while self._cur().kind in ("STAR", "SLASH", "PERCENT"):
            op_tok = self._advance()
            right = self._parse_unary()
            expr = BinaryExpr(op=op_tok.lexeme, left=expr, right=right, span=self._merge_span(expr.span, right.span))
        return expr

    def _parse_unary(self) -> Expr:
        if self._cur().kind in ("PLUS", "MINUS", "BANG"):
            op_tok = self._advance()
            self._enter_expr(op_tok.span)
            try:
                operand = self._parse_unary()
                return UnaryExpr(op=op_tok.lexeme, operand=operand, span=self._merge_span(op_tok.span, operand.span))
            finally:
                self._exit_expr()
        return self._parse_primary()

    def _parse_primary(self) -> Expr:
        tok = self._cur()
        if tok.kind == "INT_LIT":
            self._advance()
            return IntLiteral(value=tok.int_value, span=tok.span)

        if tok.kind == "IDENT":
            id_tok = self._advance()
            if self._match("LPAREN"):
                args: List[Expr] = []
                if self._cur().kind != "RPAREN":
                    while True:
                        args.append(self._parse_assignment())
                        if not self._match("COMMA"):
                            break
                rparen = self._expect("RPAREN", "expected ')' after call arguments")
                return CallExpr(
                    callee=id_tok.lexeme,
                    args=args,
                    span=self._merge_span(id_tok.span, rparen.span),
                )
            return VarRef(name=id_tok.lexeme, span=id_tok.span)

        if tok.kind == "LPAREN":
            lparen = self._advance()
            inner = self._parse_assignment()
            rparen = self._expect("RPAREN", "expected ')'")
            return ParenExpr(inner=inner, span=self._merge_span(lparen.span, rparen.span))

        self.diags.report(
            SYNTAX_ERROR,
            f"expected expression (got '{tok.lexeme or tok.kind}')",
            tok.span,
        )
        raise _ParseBailout()
