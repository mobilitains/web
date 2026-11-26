"""Parser for the old site's `[[class:label]]((arg))` notation.

This is a port of the state machine in tn_web's topicblog/tn_links.py.
It reproduces the old parser's behaviour exactly, including its quirks
(a ':' or '(' in a label aborts the match, and an aborted match is
copied through unchanged), so that the exporter converts precisely what
the Django site interpreted and nothing else.

Instead of rendering HTML, each recognised occurrence is handed to a
callback, which returns the replacement text.
"""

from collections.abc import Callable
from enum import Enum, auto

Handler = Callable[[str, str, str], str]


class _State(Enum):
    ORDINARY = auto()
    PARSING_OPEN_BRACKET = auto()
    IN_DOUBLE_BRACKET_CLASS = auto()
    IN_DOUBLE_BRACKET_LABEL = auto()
    PARSING_CLOSE_BRACKET = auto()
    EXPECTING_DOUBLE_PAREN = auto()
    PARSING_OPEN_PAREN = auto()
    IN_DOUBLE_PAREN = auto()
    PARSING_CLOSE_PAREN = auto()


def transform(text: str, handler: Handler) -> str:
    """Replace each `[[cls:label]]((arg))` in text by handler(cls, label, arg)."""
    S = _State
    out: list[str] = []
    state = S.ORDINARY
    cls = label = arg = ""

    def flush() -> None:
        # Write back whatever a failed match had consumed, in the same
        # order the old _flush() did.
        if state == S.ORDINARY:
            return
        out.append("[")
        if state == S.PARSING_OPEN_BRACKET:
            return
        out.append("[" + cls)
        if state == S.IN_DOUBLE_BRACKET_CLASS:
            return
        out.append(":" + label)
        if state == S.IN_DOUBLE_BRACKET_LABEL:
            return
        out.append("]")
        if state == S.PARSING_CLOSE_BRACKET:
            return
        out.append("]")
        if state == S.EXPECTING_DOUBLE_PAREN:
            return
        out.append("(")
        if state == S.PARSING_OPEN_PAREN:
            return
        out.append("(" + arg)
        if state == S.IN_DOUBLE_PAREN:
            return
        out.append(")")

    def abort(ch: str) -> None:
        nonlocal state, cls, label, arg
        flush()
        out.append(ch)
        state = S.ORDINARY
        cls = label = arg = ""

    for ch in text:
        if ch == "[":
            if state == S.ORDINARY:
                state = S.PARSING_OPEN_BRACKET
            elif state == S.PARSING_OPEN_BRACKET:
                state = S.IN_DOUBLE_BRACKET_CLASS
            else:
                abort(ch)
        elif ch == ":":
            if state == S.IN_DOUBLE_BRACKET_CLASS:
                state = S.IN_DOUBLE_BRACKET_LABEL
            elif state == S.IN_DOUBLE_PAREN:
                arg += ch
            else:
                abort(ch)
        elif ch == "]":
            if state == S.IN_DOUBLE_BRACKET_LABEL:
                state = S.PARSING_CLOSE_BRACKET
            elif state == S.PARSING_CLOSE_BRACKET:
                state = S.EXPECTING_DOUBLE_PAREN
            else:
                abort(ch)
        elif ch == "(":
            if state == S.EXPECTING_DOUBLE_PAREN:
                state = S.PARSING_OPEN_PAREN
            elif state == S.PARSING_OPEN_PAREN:
                state = S.IN_DOUBLE_PAREN
            else:
                abort(ch)
        elif ch == ")":
            if state == S.IN_DOUBLE_PAREN:
                state = S.PARSING_CLOSE_PAREN
            elif state == S.PARSING_CLOSE_PAREN:
                out.append(handler(cls, label, arg))
                state = S.ORDINARY
                cls = label = arg = ""
            else:
                abort(ch)
        elif state == S.IN_DOUBLE_BRACKET_CLASS:
            cls += ch
        elif state == S.IN_DOUBLE_BRACKET_LABEL:
            label += ch
        elif state == S.IN_DOUBLE_PAREN:
            arg += ch
        elif state == S.ORDINARY:
            out.append(ch)
        else:
            abort(ch)
    abort("")
    return "".join(out)
