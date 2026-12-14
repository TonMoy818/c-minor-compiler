"""Diagnostics, source spans, and error categories for the C Minor compiler."""

from dataclasses import dataclass, field
from typing import List, Optional
import sys


# Compulsory diagnostic categories (CM-DIA-002)
LEXICAL_ERROR = "LEXICAL_ERROR"
SYNTAX_ERROR = "SYNTAX_ERROR"
NAME_ERROR = "NAME_ERROR"
TYPE_ERROR = "TYPE_ERROR"
CALL_ERROR = "CALL_ERROR"
RETURN_ERROR = "RETURN_ERROR"
CONTROL_FLOW_ERROR = "CONTROL_FLOW_ERROR"
UNSUPPORTED_FEATURE = "UNSUPPORTED_FEATURE"
UNSUPPORTED_PREPROCESSING_DIRECTIVE = "UNSUPPORTED_PREPROCESSING_DIRECTIVE"
UNSUPPORTED_LINE_SPLICING = "UNSUPPORTED_LINE_SPLICING"
IO_ERROR = "IO_ERROR"
BACKEND_ERROR = "BACKEND_ERROR"
COMMAND_ERROR = "COMMAND_ERROR"
LIMIT_ERROR = "LIMIT_ERROR"


@dataclass(frozen=True)
class SourceSpan:
    """1-based source location span."""
    file: str
    line: int
    col: int
    end_line: int = 0
    end_col: int = 0

    def __post_init__(self) -> None:
        if self.end_line == 0:
            object.__setattr__(self, "end_line", self.line)
        if self.end_col == 0:
            object.__setattr__(self, "end_col", self.col)

    def format_short(self) -> str:
        return f"{self.file}:{self.line}:{self.col}"

    def format_span(self) -> str:
        if self.line == self.end_line and self.col == self.end_col:
            return f"{self.line}:{self.col}"
        return f"{self.line}:{self.col}-{self.end_line}:{self.end_col}"


@dataclass(frozen=True)
class Diagnostic:
    """Structured compiler diagnostic."""
    category: str
    severity: str  # "error" | "note"
    message: str
    span: Optional[SourceSpan] = None
    related_span: Optional[SourceSpan] = None
    related_message: Optional[str] = None

    def format(self) -> str:
        loc = f"{self.span.format_short()}: " if self.span else ""
        lines = [f"{self.category}: {self.severity}: {loc}{self.message}"]
        if self.related_span and self.related_message:
            lines.append(f"  note: {self.related_span.format_short()}: {self.related_message}")
        return "\n".join(lines)


@dataclass
class DiagnosticEngine:
    """Collects diagnostics with cascade protection."""
    max_errors: int = 50
    diagnostics: List[Diagnostic] = field(default_factory=list)
    _seen_keys: set = field(default_factory=set, repr=False)

    @property
    def has_errors(self) -> bool:
        return any(d.severity == "error" for d in self.diagnostics)

    @property
    def error_count(self) -> int:
        return sum(1 for d in self.diagnostics if d.severity == "error")

    def report(
        self,
        category: str,
        message: str,
        span: Optional[SourceSpan] = None,
        related_span: Optional[SourceSpan] = None,
        related_message: Optional[str] = None,
        severity: str = "error",
    ) -> None:
        if severity == "error" and self.error_count >= self.max_errors:
            return
        key = (category, span.file if span else "", span.line if span else 0, span.col if span else 0, message)
        if key in self._seen_keys:
            return
        self._seen_keys.add(key)
        self.diagnostics.append(
            Diagnostic(
                category=category,
                severity=severity,
                message=message,
                span=span,
                related_span=related_span,
                related_message=related_message,
            )
        )

    def emit_all(self, stream=None) -> None:
        out = stream if stream is not None else sys.stderr
        for d in self.diagnostics:
            print(d.format(), file=out)
