"""Lexical analyzer for C Minor (CM-LEX-001 through CM-LEX-007)."""

from dataclasses import dataclass
from typing import List
from .diagnostics import (
    DiagnosticEngine,
    LEXICAL_ERROR,
    LIMIT_ERROR,
    SourceSpan,
    UNSUPPORTED_FEATURE,
    UNSUPPORTED_LINE_SPLICING,
    UNSUPPORTED_PREPROCESSING_DIRECTIVE,
)

MAX_INPUT_BYTES = 4 * 1024 * 1024  # 4 MiB (well above 32 KiB minimum)
MAX_TOKENS = 500_000               # well above 4,000 token minimum

KEYWORDS = {
    "int",
    "void",
    "if",
    "else",
    "while",
    "for",
    "break",
    "continue",
    "return",
}

# C23 reserved words that are NOT in C Minor and cannot be used as identifiers (CM-LEX-001)
C23_RESERVED_WORDS = {
    "alignas", "alignof", "auto", "bool", "case", "char", "const", "constexpr",
    "default", "do", "double", "enum", "extern", "false", "float", "goto",
    "inline", "long", "nullptr", "register", "restrict", "short", "signed",
    "sizeof", "static", "static_assert", "struct", "switch", "thread_local",
    "true", "typedef", "typeof", "typeof_unqual", "union", "unsigned",
    "volatile", "_Alignas", "_Alignof", "_Atomic", "_BitInt", "_Bool",
    "_Complex", "_Decimal128", "_Decimal32", "_Decimal64", "_Generic",
    "_Imaginary", "_Noreturn", "_Static_assert", "_Thread_local",
}

TWO_CHAR_VALID = {
    "<=": "LE",
    ">=": "GE",
    "==": "EQ",
    "!=": "NE",
    "&&": "AND",
    "||": "OR",
}

ONE_CHAR_VALID = {
    "(": "LPAREN",
    ")": "RPAREN",
    "{": "LBRACE",
    "}": "RBRACE",
    ";": "SEMI",
    ",": "COMMA",
    "+": "PLUS",
    "-": "MINUS",
    "*": "STAR",
    "/": "SLASH",
    "%": "PERCENT",
    "<": "LT",
    ">": "GT",
    "!": "BANG",
    "=": "ASSIGN",
}

THREE_CHAR_UNSUPPORTED = {"<<=", ">>=", "..."}
TWO_CHAR_UNSUPPORTED = {
    "++", "--", "+=", "-=", "*=", "/=", "%=", "<<", ">>",
    "&=", "|=", "^=", "->", "##",
}
ONE_CHAR_UNSUPPORTED = {"?", ":", "&", "|", "^", "~", "[", "]", "."}


@dataclass(frozen=True)
class Token:
    kind: str
    lexeme: str
    span: SourceSpan
    int_value: int = 0


class Lexer:
    """Handwritten scanner for C Minor."""

    def __init__(self, source: str, filename: str, diags: DiagnosticEngine) -> None:
        self.src = source
        self.n = len(source)
        self.filename = filename
        self.diags = diags
        self.pos = 0
        self.line = 1
        self.col = 1
        self.at_line_start = True

    def _peek(self, offset: int = 0) -> str:
        idx = self.pos + offset
        if idx < self.n:
            return self.src[idx]
        return ""

    def _advance(self, count: int = 1) -> None:
        for _ in range(count):
            if self.pos >= self.n:
                return
            ch = self.src[self.pos]
            self.pos += 1
            if ch == "\n":
                self.line += 1
                self.col = 1
                self.at_line_start = True
            else:
                self.col += 1

    def _make_span(self, start_line: int, start_col: int, end_line: int, end_col: int) -> SourceSpan:
        return SourceSpan(self.filename, start_line, start_col, end_line, end_col)

    def tokenize(self) -> List[Token]:
        tokens: List[Token] = []
        if len(self.src.encode("utf-8", errors="replace")) > MAX_INPUT_BYTES:
            self.diags.report(
                LIMIT_ERROR,
                f"input size exceeds maximum supported limit ({MAX_INPUT_BYTES} bytes)",
                SourceSpan(self.filename, 1, 1),
            )
            return tokens

        while self.pos < self.n:
            ch = self._peek()

            # Newlines: LF or CRLF
            if ch == "\r" and self._peek(1) == "\n":
                self._advance(1)  # consume \r
                self._advance(1)  # consume \n -> updates line/col/at_line_start
                continue
            if ch == "\n":
                self._advance(1)
                continue

            # Horizontal/vertical ASCII whitespace (space, \t, \v, \f)
            if ch in (" ", "\t", "\v", "\f"):
                self._advance(1)
                continue

            # Bare \r not followed by \n
            if ch == "\r":
                sp = SourceSpan(self.filename, self.line, self.col)
                self.diags.report(LEXICAL_ERROR, "stray carriage return character", sp)
                self._advance(1)
                continue

            # Backslash line splicing check (CM-LEX-006)
            if ch == "\\":
                sp = SourceSpan(self.filename, self.line, self.col)
                nxt = self._peek(1)
                if nxt == "\n" or (nxt == "\r" and self._peek(2) == "\n"):
                    self.diags.report(
                        UNSUPPORTED_LINE_SPLICING,
                        "backslash-newline line splicing is not supported in C Minor",
                        sp,
                    )
                    self._advance(1)  # consume '\' only; newline handled next iteration
                else:
                    self.diags.report(LEXICAL_ERROR, "unexpected character '\\'", sp)
                    self._advance(1)
                self.at_line_start = False
                continue

            # Comments: // and /* ... */
            if ch == "/" and self._peek(1) == "/":
                self._advance(2)
                while self.pos < self.n:
                    c = self._peek()
                    if c == "\n" or (c == "\r" and self._peek(1) == "\n"):
                        break
                    self._advance(1)
                continue

            if ch == "/" and self._peek(1) == "*":
                start_l, start_c = self.line, self.col
                self._advance(2)
                closed = False
                while self.pos < self.n:
                    if self._peek() == "*" and self._peek(1) == "/":
                        self._advance(2)
                        closed = True
                        break
                    if self._peek() == "\r" and self._peek(1) == "\n":
                        self._advance(2)
                    else:
                        self._advance(1)
                if not closed:
                    self.diags.report(
                        LEXICAL_ERROR,
                        "unterminated block comment",
                        SourceSpan(self.filename, start_l, start_c),
                    )
                continue

            # Preprocessing directives: # or %: (CM-LEX-005)
            if ch == "#" or (ch == "%" and self._peek(1) == ":"):
                start_l, start_c = self.line, self.col
                is_digraph = (ch == "%")
                if self.at_line_start:
                    # Check ##? No, at line start # or %: is directive
                    self.diags.report(
                        UNSUPPORTED_PREPROCESSING_DIRECTIVE,
                        "preprocessing directives are not supported in C Minor",
                        SourceSpan(self.filename, start_l, start_c),
                    )
                    # Skip to end of line
                    while self.pos < self.n:
                        c = self._peek()
                        if c == "\n" or (c == "\r" and self._peek(1) == "\n"):
                            break
                        self._advance(1)
                else:
                    if ch == "#" and self._peek(1) == "#":
                        self.diags.report(
                            UNSUPPORTED_FEATURE,
                            "token-pasting operator '##' is not supported in C Minor",
                            SourceSpan(self.filename, start_l, start_c),
                        )
                        self._advance(2)
                    else:
                        tok_str = "%:" if is_digraph else "#"
                        self.diags.report(
                            LEXICAL_ERROR,
                            f"unexpected '{tok_str}' outside comment or directive position",
                            SourceSpan(self.filename, start_l, start_c),
                        )
                        self._advance(2 if is_digraph else 1)
                    self.at_line_start = False
                continue

            # Non-ASCII characters (CM-LEX-006)
            if ord(ch) > 127:
                sp = SourceSpan(self.filename, self.line, self.col)
                self.diags.report(
                    LEXICAL_ERROR,
                    f"unsupported non-ASCII source character (U+{ord(ch):04X})",
                    sp,
                )
                self._advance(1)
                self.at_line_start = False
                continue

            # Identifiers & Keywords (CM-LEX-001)
            if ch.isascii() and (ch.isalpha() or ch == "_"):
                start_l, start_c = self.line, self.col
                start_pos = self.pos
                while self.pos < self.n and (self._peek().isascii() and (self._peek().isalnum() or self._peek() == "_")):
                    self._advance(1)
                lexeme = self.src[start_pos:self.pos]
                sp = self._make_span(start_l, start_c, self.line, max(start_c, self.col - 1))
                self.at_line_start = False
                if lexeme in KEYWORDS:
                    tokens.append(Token(f"KW_{lexeme.upper()}", lexeme, sp))
                elif lexeme in C23_RESERVED_WORDS:
                    self.diags.report(
                        UNSUPPORTED_FEATURE,
                        f"C23 keyword '{lexeme}' is not supported in C Minor",
                        sp,
                    )
                else:
                    tokens.append(Token("IDENT", lexeme, sp))
                if len(tokens) > MAX_TOKENS:
                    self.diags.report(LIMIT_ERROR, f"token count exceeds limit ({MAX_TOKENS})", sp)
                    return tokens
                continue

            # Integer literals (CM-LEX-002)
            if ch.isascii() and ch.isdigit():
                start_l, start_c = self.line, self.col
                start_pos = self.pos
                tok = self._scan_number(start_l, start_c, start_pos)
                self.at_line_start = False
                if tok is not None:
                    tokens.append(tok)
                    if len(tokens) > MAX_TOKENS:
                        self.diags.report(LIMIT_ERROR, f"token count exceeds limit ({MAX_TOKENS})", tok.span)
                        return tokens
                continue

            # Quoted string or character literals (CM-LEX-007)
            if ch in ('"', "'"):
                self._scan_quoted(ch)
                self.at_line_start = False
                continue

            # 3-char unsupported operators
            three = self.src[self.pos:self.pos + 3]
            if three in THREE_CHAR_UNSUPPORTED:
                sp = SourceSpan(self.filename, self.line, self.col, self.line, self.col + 2)
                self.diags.report(
                    UNSUPPORTED_FEATURE,
                    f"operator '{three}' is not supported in C Minor",
                    sp,
                )
                self._advance(3)
                self.at_line_start = False
                continue

            # 2-char valid or unsupported operators
            two = self.src[self.pos:self.pos + 2]
            if two in TWO_CHAR_VALID:
                sp = SourceSpan(self.filename, self.line, self.col, self.line, self.col + 1)
                tokens.append(Token(TWO_CHAR_VALID[two], two, sp))
                self._advance(2)
                self.at_line_start = False
                if len(tokens) > MAX_TOKENS:
                    self.diags.report(LIMIT_ERROR, f"token count exceeds limit ({MAX_TOKENS})", sp)
                    return tokens
                continue

            if two in TWO_CHAR_UNSUPPORTED:
                sp = SourceSpan(self.filename, self.line, self.col, self.line, self.col + 1)
                self.diags.report(
                    UNSUPPORTED_FEATURE,
                    f"operator '{two}' is not supported in C Minor",
                    sp,
                )
                self._advance(2)
                self.at_line_start = False
                continue

            # 1-char valid operators/punctuators
            if ch in ONE_CHAR_VALID:
                sp = SourceSpan(self.filename, self.line, self.col)
                tokens.append(Token(ONE_CHAR_VALID[ch], ch, sp))
                self._advance(1)
                self.at_line_start = False
                if len(tokens) > MAX_TOKENS:
                    self.diags.report(LIMIT_ERROR, f"token count exceeds limit ({MAX_TOKENS})", sp)
                    return tokens
                continue

            # 1-char unsupported operators/punctuators
            if ch in ONE_CHAR_UNSUPPORTED:
                sp = SourceSpan(self.filename, self.line, self.col)
                self.diags.report(
                    UNSUPPORTED_FEATURE,
                    f"operator/punctuator '{ch}' is not supported in C Minor",
                    sp,
                )
                self._advance(1)
                self.at_line_start = False
                continue

            # Unknown ASCII character
            sp = SourceSpan(self.filename, self.line, self.col)
            self.diags.report(LEXICAL_ERROR, f"unexpected character '{ch}'", sp)
            self._advance(1)
            self.at_line_start = False

        eof_span = SourceSpan(self.filename, self.line, self.col)
        tokens.append(Token("EOF", "", eof_span))
        return tokens

    def _scan_number(self, start_l: int, start_c: int, start_pos: int):
        # Consume initial digits
        while self.pos < self.n and self._peek().isascii() and self._peek().isdigit():
            self._advance(1)

        # Check for float literal like 1.0 or 1e5 / 1E5
        if self._peek() == "." or (self._peek() in ("e", "E") and (self._peek(1).isdigit() or self._peek(1) in ("+", "-"))):
            if self._peek() == ".":
                self._advance(1)
                while self.pos < self.n and self._peek().isascii() and self._peek().isdigit():
                    self._advance(1)
            if self._peek() in ("e", "E"):
                self._advance(1)
                if self._peek() in ("+", "-"):
                    self._advance(1)
                while self.pos < self.n and self._peek().isascii() and (self._peek().isalnum() or self._peek() == "_"):
                    self._advance(1)
            # Consume any trailing alphanumeric suffix
            while self.pos < self.n and self._peek().isascii() and (self._peek().isalnum() or self._peek() == "_"):
                self._advance(1)
            lexeme = self.src[start_pos:self.pos]
            sp = self._make_span(start_l, start_c, self.line, max(start_c, self.col - 1))
            self.diags.report(
                UNSUPPORTED_FEATURE,
                f"floating-point literal '{lexeme}' is not supported in C Minor",
                sp,
            )
            return None

        # Check for trailing letters/underscores (0x10, 0b10, 4u, 123abc)
        if self.pos < self.n and self._peek().isascii() and (self._peek().isalpha() or self._peek() == "_"):
            while self.pos < self.n and self._peek().isascii() and (self._peek().isalnum() or self._peek() == "_"):
                self._advance(1)
            lexeme = self.src[start_pos:self.pos]
            sp = self._make_span(start_l, start_c, self.line, max(start_c, self.col - 1))
            self.diags.report(
                UNSUPPORTED_FEATURE,
                f"unsupported or malformed integer literal '{lexeme}'",
                sp,
            )
            return None

        lexeme = self.src[start_pos:self.pos]
        sp = self._make_span(start_l, start_c, self.line, max(start_c, self.col - 1))

        # Leading-zero check (00, 012)
        if len(lexeme) > 1 and lexeme[0] == "0":
            self.diags.report(
                UNSUPPORTED_FEATURE,
                f"leading-zero integer literal '{lexeme}' is not supported in C Minor",
                sp,
            )
            return None

        val = int(lexeme)
        if val > 2147483647:
            self.diags.report(
                UNSUPPORTED_FEATURE,
                f"integer literal '{lexeme}' exceeds 32-bit signed int maximum (2147483647)",
                sp,
            )
            return None

        return Token("INT_LIT", lexeme, sp, int_value=val)

    def _scan_quoted(self, quote: str) -> None:
        start_l, start_c = self.line, self.col
        self._advance(1)
        closed = False
        while self.pos < self.n:
            c = self._peek()
            if c == "\n" or (c == "\r" and self._peek(1) == "\n"):
                break
            if c == "\\" and self._peek(1) not in ("", "\n", "\r"):
                self._advance(2)
                continue
            if c == quote:
                self._advance(1)
                closed = True
                break
            self._advance(1)
        sp = self._make_span(start_l, start_c, self.line, max(start_c, self.col - 1))
        kind_name = "string" if quote == '"' else "character"
        if not closed:
            self.diags.report(LEXICAL_ERROR, f"unterminated {kind_name} literal", sp)
        else:
            self.diags.report(
                UNSUPPORTED_FEATURE,
                f"{kind_name} literals are not supported in C Minor",
                sp,
            )
