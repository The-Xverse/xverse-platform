"""Bounded parser for the DBC subset used by the X-COM vehicle profile (capability 026, T021).

Supported statements: ``VERSION``, ``NS_`` (skipped), ``BS_`` (skipped), ``BU_``, ``BO_``,
``SG_`` (intel ``@1`` / motorola ``@0``, signed ``-`` / unsigned ``+``, factor/offset,
``[min|max]``, unit, receivers), ``BA_DEF_``/``BA_DEF_DEF_``/``BA_`` (only the message attributes
``VFrameFormat``, ``CANFD_BRS`` and ``GenMsgCycleTime`` are interpreted) and
``SIG_VALTYPE_``. Comments, value tables and the other ``;``-terminated statements are skipped.

Multiplexed signals (``M``/``mN``), extended multiplexing (``SG_MUL_VAL_``) and IEEE float
signals (``SIG_VALTYPE_`` 1/2) are recorded and rejected by the compiler for bound frames with
``XCV-E032``. Syntax errors raise :class:`DbcError` with ``XCV-E031`` and a line number.

Standard library only; no file access (the caller passes text).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

__all__ = ["DbcError", "DbcFile", "DbcMessage", "DbcSignal", "parse_dbc"]

MAX_DBC_BYTES = 4 * 1024 * 1024
EXTENDED_FLAG = 0x80000000
INDEPENDENT_SIGNALS_ID = 0xC0000000

_TOKEN = re.compile(
    r'"(?:[^"\\]|\\.)*"'  # string (may span lines)
    r"|-?\d+(?:\.\d*)?(?:[eE][+-]?\d+)?"  # number
    r"|[A-Za-z_][A-Za-z0-9_]*"  # identifier / keyword
    r"|[:|@()\[\],;+\-]"  # punctuation
    r"|\S",  # anything else (syntax error)
    re.DOTALL,
)

# Statements that are skipped up to and including their terminating ';'.
_SKIPPED_TERMINATED = frozenset({
    "CM_", "VAL_", "VAL_TABLE_", "BO_TX_BU_", "SIG_GROUP_", "EV_", "ENVVAR_DATA_", "SGTYPE_",
    "SGTYPE_VAL_", "BA_DEF_SGTYPE_", "BA_SGTYPE_", "SIG_TYPE_REF_", "SIGTYPE_VALTYPE_", "CAT_DEF_",
    "CAT_", "FILTER", "BA_DEF_REL_", "BA_REL_", "BA_DEF_DEF_REL_", "BU_SG_REL_", "BU_EV_REL_",
    "BU_BO_REL_", "NS_DESC_", "EV_DATA_",
})
_KEYWORDS = frozenset({
    "VERSION", "NS_", "BS_", "BU_", "BO_", "SG_", "BA_DEF_", "BA_DEF_DEF_", "BA_", "SIG_VALTYPE_",
    "SG_MUL_VAL_",
}) | _SKIPPED_TERMINATED


class DbcError(Exception):
    """A classified DBC failure with a stable code and a 1-based line number."""

    def __init__(self, code: str, message: str, line: int | None = None) -> None:
        location = f" (line {line})" if line is not None else ""
        super().__init__(f"{code}: {message}{location}")
        self.code = code
        self.message = f"{message}{location}"
        self.line = line


@dataclass
class DbcSignal:
    """One ``SG_`` entry in DBC bit numbering."""

    name: str
    start_bit: int
    length: int
    byte_order: str  # "intel" | "motorola"
    signed: bool
    factor: float
    offset: float
    minimum: float
    maximum: float
    unit: str
    receivers: tuple[str, ...]
    multiplexing: str | None = None
    value_type: int = 0  # 0 integer, 1 float32, 2 float64
    line: int = 0


@dataclass
class DbcMessage:
    """One ``BO_`` entry; ``fd``/``brs``/``cycle_ms`` are ``None`` when no attribute is present."""

    raw_id: int
    can_id: int
    extended: bool
    name: str
    length: int
    sender: str
    signals: list[DbcSignal] = field(default_factory=list)
    fd: bool | None = None
    brs: bool | None = None
    cycle_ms: int | None = None
    line: int = 0


@dataclass
class DbcFile:
    """Parsed DBC subset."""

    version: str
    nodes: tuple[str, ...]
    messages: dict[str, DbcMessage]
    extended_multiplexing: bool = False


@dataclass
class _Token:
    kind: str  # "str" | "num" | "id" | "punct"
    text: str
    line: int


def _tokenize(text: str) -> list[_Token]:
    tokens: list[_Token] = []
    line = 1
    position = 0
    length = len(text)
    while position < length:
        character = text[position]
        if character == "\n":
            line += 1
            position += 1
            continue
        if character.isspace():
            position += 1
            continue
        match = _TOKEN.match(text, position)
        if match is None:  # pragma: no cover - the final alternative matches any character
            raise DbcError("XCV-E031", "unreadable DBC character", line)
        value = match.group(0)
        if value.startswith('"'):
            if len(value) < 2 or not value.endswith('"'):
                raise DbcError("XCV-E031", "unterminated DBC string", line)
            kind = "str"
        elif value[0].isdigit() or (value[0] == "-" and len(value) > 1):
            kind = "num"
        elif value[0].isalpha() or value[0] == "_":
            kind = "id"
        elif value in ":|@()[],;+-":
            kind = "punct"
        else:
            raise DbcError("XCV-E031", f"unexpected DBC character {value!r}", line)
        tokens.append(_Token(kind, value, line))
        line += value.count("\n")
        position = match.end()
    return tokens


def _unquote(token: _Token) -> str:
    return token.text[1:-1].replace('\\"', '"').replace("\\\\", "\\")


class _Parser:
    def __init__(self, tokens: list[_Token]) -> None:
        self.tokens = tokens
        self.index = 0

    def peek(self) -> _Token | None:
        return self.tokens[self.index] if self.index < len(self.tokens) else None

    def line(self) -> int | None:
        token = self.peek()
        if token is not None:
            return token.line
        return self.tokens[-1].line if self.tokens else None

    def take(self) -> _Token:
        token = self.peek()
        if token is None:
            raise DbcError("XCV-E031", "unexpected end of DBC input", self.line())
        self.index += 1
        return token

    def expect(self, text: str) -> _Token:
        token = self.take()
        if token.text != text:
            raise DbcError("XCV-E031", f"expected {text!r} but found {token.text!r}", token.line)
        return token

    def expect_kind(self, kind: str, what: str) -> _Token:
        token = self.take()
        if token.kind != kind:
            raise DbcError("XCV-E031", f"expected {what} but found {token.text!r}", token.line)
        return token

    def integer(self, what: str) -> int:
        token = self.expect_kind("num", what)
        if not re.fullmatch(r"-?\d+", token.text):
            raise DbcError("XCV-E031", f"{what} must be an integer", token.line)
        return int(token.text)

    def number(self, what: str) -> float:
        token = self.take()
        text = token.text
        if token.text in "+-" and self.peek() is not None and self.peek().kind == "num":
            text = token.text + self.take().text
        elif token.kind != "num":
            raise DbcError("XCV-E031", f"expected {what} but found {token.text!r}", token.line)
        value = float(text)
        if not math.isfinite(value):
            raise DbcError("XCV-E031", f"{what} is not finite", token.line)
        return value

    def skip_to_semicolon(self) -> None:
        while True:
            token = self.take()
            if token.text == ";":
                return

    def at_keyword(self) -> bool:
        token = self.peek()
        return token is None or (token.kind == "id" and token.text in _KEYWORDS)


def parse_dbc(text: str) -> DbcFile:
    """Parse DBC text into the supported subset or raise :class:`DbcError`."""

    if len(text.encode("utf-8")) > MAX_DBC_BYTES:
        raise DbcError("XCV-E031", f"DBC exceeds {MAX_DBC_BYTES} bytes")
    parser = _Parser(_tokenize(text))
    version = ""
    nodes: list[str] = []
    messages: dict[str, DbcMessage] = {}
    by_raw_id: dict[int, DbcMessage] = {}
    current: DbcMessage | None = None
    attribute_enums: dict[str, list[str]] = {}
    attribute_defaults: dict[str, str] = {}
    message_attributes: list[tuple[str, int, _Token]] = []
    value_types: list[tuple[int, str, int, int]] = []
    extended_multiplexing = False

    while parser.peek() is not None:
        token = parser.take()
        if token.kind != "id":
            raise DbcError("XCV-E031", f"unexpected token {token.text!r} at statement start", token.line)
        keyword = token.text
        if keyword == "VERSION":
            version = _unquote(parser.expect_kind("str", "version string"))
            current = None
        elif keyword == "NS_":
            parser.expect(":")
            while parser.peek() is not None and parser.peek().text != "BS_":
                parser.take()
            current = None
        elif keyword == "BS_":
            parser.expect(":")
            while not parser.at_keyword():
                parser.take()
            current = None
        elif keyword == "BU_":
            parser.expect(":")
            while not parser.at_keyword():
                nodes.append(parser.expect_kind("id", "node name").text)
            current = None
        elif keyword == "BO_":
            raw_id = parser.integer("message id")
            name = parser.expect_kind("id", "message name").text
            parser.expect(":")
            length = parser.integer("message length")
            sender = parser.expect_kind("id", "message sender").text
            if raw_id < 0 or raw_id > 0xFFFFFFFF:
                raise DbcError("XCV-E031", f"message {name} id out of range", token.line)
            extended = bool(raw_id & EXTENDED_FLAG)
            can_id = raw_id & 0x1FFFFFFF if extended else raw_id
            if not extended and can_id > 0x7FF and raw_id != INDEPENDENT_SIGNALS_ID:
                raise DbcError("XCV-E031", f"message {name} standard id exceeds 0x7FF", token.line)
            if name in messages:
                raise DbcError("XCV-E031", f"duplicate message name {name}", token.line)
            if raw_id in by_raw_id and raw_id != INDEPENDENT_SIGNALS_ID:
                raise DbcError("XCV-E031", f"duplicate message id {raw_id}", token.line)
            if length < 0 or length > 64:
                raise DbcError("XCV-E031", f"message {name} length {length} exceeds 64", token.line)
            current = DbcMessage(raw_id, can_id, extended, name, length, sender, line=token.line)
            if raw_id != INDEPENDENT_SIGNALS_ID:
                messages[name] = current
                by_raw_id[raw_id] = current
        elif keyword == "SG_":
            if current is None:
                raise DbcError("XCV-E031", "SG_ outside a BO_ message", token.line)
            name = parser.expect_kind("id", "signal name").text
            multiplexing = None
            if parser.peek() is not None and parser.peek().kind == "id":
                multiplexing = parser.take().text
                if not re.fullmatch(r"M|m\d+M?", multiplexing):
                    raise DbcError("XCV-E031", f"invalid multiplexer indicator {multiplexing!r}", token.line)
            parser.expect(":")
            start = parser.integer("start bit")
            parser.expect("|")
            size = parser.integer("signal length")
            parser.expect("@")
            order_token = parser.expect_kind("num", "byte order")
            if order_token.text not in ("0", "1"):
                raise DbcError("XCV-E031", "byte order must be @0 (motorola) or @1 (intel)", order_token.line)
            sign_token = parser.take()
            if sign_token.text not in ("+", "-"):
                raise DbcError("XCV-E031", "value type must be + (unsigned) or - (signed)", sign_token.line)
            parser.expect("(")
            factor = parser.number("factor")
            parser.expect(",")
            offset = parser.number("offset")
            parser.expect(")")
            parser.expect("[")
            minimum = parser.number("minimum")
            parser.expect("|")
            maximum = parser.number("maximum")
            parser.expect("]")
            unit = _unquote(parser.expect_kind("str", "unit string"))
            receivers: list[str] = []
            while not parser.at_keyword():
                receiver = parser.take()
                if receiver.text == ",":
                    continue
                if receiver.kind != "id":
                    raise DbcError("XCV-E031", f"invalid receiver {receiver.text!r}", receiver.line)
                receivers.append(receiver.text)
            if any(signal.name == name for signal in current.signals):
                raise DbcError("XCV-E031", f"duplicate signal {name} in {current.name}", token.line)
            current.signals.append(DbcSignal(
                name=name, start_bit=start, length=size,
                byte_order="intel" if order_token.text == "1" else "motorola",
                signed=sign_token.text == "-", factor=factor, offset=offset, minimum=minimum,
                maximum=maximum, unit=unit, receivers=tuple(receivers), multiplexing=multiplexing,
                line=token.line,
            ))
        elif keyword == "BA_DEF_":
            current = None
            scope = None
            if parser.peek() is not None and parser.peek().kind == "id" and parser.peek().text in ("BU_", "BO_", "SG_", "EV_"):
                scope = parser.take().text
            attribute = _unquote(parser.expect_kind("str", "attribute name"))
            kind_token = parser.expect_kind("id", "attribute type")
            if scope == "BO_" and kind_token.text == "ENUM":
                labels: list[str] = []
                while True:
                    item = parser.take()
                    if item.text == ";":
                        break
                    if item.text == ",":
                        continue
                    if item.kind != "str":
                        raise DbcError("XCV-E031", "ENUM values must be strings", item.line)
                    labels.append(_unquote(item))
                attribute_enums[attribute] = labels
            else:
                parser.skip_to_semicolon()
        elif keyword == "BA_DEF_DEF_":
            current = None
            attribute = _unquote(parser.expect_kind("str", "attribute name"))
            value = parser.take()
            attribute_defaults[attribute] = _unquote(value) if value.kind == "str" else value.text
            parser.expect(";")
        elif keyword == "BA_":
            current = None
            attribute = _unquote(parser.expect_kind("str", "attribute name"))
            scope_token = parser.peek()
            if scope_token is not None and scope_token.kind == "id" and scope_token.text == "BO_":
                parser.take()
                raw_id = parser.integer("message id")
                value = parser.take()
                parser.expect(";")
                message_attributes.append((attribute, raw_id, value))
            else:
                parser.skip_to_semicolon()
        elif keyword == "SIG_VALTYPE_":
            current = None
            raw_id = parser.integer("message id")
            name = parser.expect_kind("id", "signal name").text
            if parser.peek() is not None and parser.peek().text == ":":
                parser.take()
            kind_value = parser.integer("signal value type")
            parser.expect(";")
            value_types.append((raw_id, name, kind_value, token.line))
        elif keyword == "SG_MUL_VAL_":
            current = None
            extended_multiplexing = True
            parser.skip_to_semicolon()
        elif keyword in _SKIPPED_TERMINATED:
            current = None
            parser.skip_to_semicolon()
        else:
            raise DbcError("XCV-E031", f"unsupported DBC statement {keyword!r}", token.line)

    def attribute_label(attribute: str, value: _Token) -> str:
        enum = attribute_enums.get(attribute)
        if enum is not None and value.kind == "num" and re.fullmatch(r"\d+", value.text):
            index = int(value.text)
            if index >= len(enum):
                raise DbcError("XCV-E031", f"{attribute} enum index {index} out of range", value.line)
            return enum[index]
        return _unquote(value) if value.kind == "str" else value.text

    default_format = attribute_defaults.get("VFrameFormat")
    for message in messages.values():
        if default_format is not None:
            message.fd = default_format.endswith("_FD")
    for attribute, raw_id, value in message_attributes:
        message = by_raw_id.get(raw_id)
        if message is None:
            raise DbcError("XCV-E031", f"BA_ {attribute} names unknown message id {raw_id}", value.line)
        label = attribute_label(attribute, value)
        if attribute == "VFrameFormat":
            message.fd = label.endswith("_FD")
        elif attribute == "CANFD_BRS":
            message.brs = label.strip() in ("1", "true", "True")
        elif attribute == "GenMsgCycleTime":
            if not re.fullmatch(r"\d+", label):
                raise DbcError("XCV-E031", "GenMsgCycleTime must be a non-negative integer", value.line)
            message.cycle_ms = int(label) or None
    for raw_id, name, kind_value, line in value_types:
        message = by_raw_id.get(raw_id)
        signal = None if message is None else next((s for s in message.signals if s.name == name), None)
        if signal is None:
            raise DbcError("XCV-E031", f"SIG_VALTYPE_ names unknown signal {name}", line)
        signal.value_type = kind_value
    return DbcFile(version, tuple(nodes), messages, extended_multiplexing)
