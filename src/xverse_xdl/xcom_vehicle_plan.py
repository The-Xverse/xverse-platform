"""X-COM vehicle-network binding compiler (capability 026, task T021, FR-012).

Compiles XDL Profile ``io.xverse.xcom.vehicle`` v0.1 content into the canonical vehicle binding
table defined by ``specs/026-xcom-vehicle-network-protocols/contracts/binding-table.md``:

1. ``binding-table.json`` - canonical JSON (UTF-8, sorted keys, compact separators) with
   ``"schema": "xverse.xcom.vehicle.binding-table/0.1"`` and ``"digest": "sha256:<hex>"``
   computed over the canonical document without the ``digest`` member; and
2. ``<name>_bindings.hpp`` - self-contained generated C++ ``inline constexpr`` tables in namespace
   ``xverse::xcom_vehicle::generated::<name>`` (only ``<array>`` and ``<cstdint>``), plus
   ``kBindingTableDigest``.

Input is the normalized graph produced by the repository's XDL validator (the same form that
``xcom_plan`` consumes). The payload is attached at the resource-level extensions of exactly one
Deployment and refers to System ``flows`` (X-COM routes), ``networks``, ``links``, ``nodes`` and
``protocols`` by identifier; every network it realizes must also be bound to the vehicle Profile by
a Deployment ``networkBindings`` entry.

The compile core imports only the standard library (plus the sibling stdlib-only modules
``xcom_vehicle_schema`` and ``xcom_vehicle_dbc``); it reads only the referenced DBC files below an
explicit root and never opens sockets or starts processes. The file-based entry point
(:func:`compile_files`, used by the CLI) runs the repository's existing XDL validator first.
Every rejection carries a stable ``XCV-E###`` code and a JSON pointer. Equal inputs produce
byte-identical outputs.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Callable

from .xcom_vehicle_dbc import DbcError, DbcFile, parse_dbc
from .xcom_vehicle_schema import schema_errors

__all__ = [
    "BINDING_TABLE_SCHEMA", "CAN_FD_LENGTHS", "ERROR_CODES", "GENERATOR", "GENERATOR_VERSION",
    "PROFILE_NAMESPACE", "PROFILE_SCHEMA_ID", "CompileResult", "XcvError", "XcvRejected",
    "canonical_bytes", "compile_binding_table", "compile_files", "compute_digest", "emit_header",
    "load_profile_schema", "main", "signal_bits",
]

PROFILE_NAMESPACE = "io.xverse.xcom.vehicle"
PROFILE_SCHEMA_ID = "https://xverse.io/profiles/xcom-vehicle/v0.1/schema.json"
PROFILE_SCHEMA_FILE = "xcom-vehicle-v0.1.schema.json"
BINDING_TABLE_SCHEMA = "xverse.xcom.vehicle.binding-table/0.1"
GENERATOR = "xverse_xdl.xcom_vehicle_plan"
GENERATOR_VERSION = "0.1.0"
API_VERSION = "xverse.io/xdl/v1alpha1"
PAYLOAD_POINTER = f"/extensions/{PROFILE_NAMESPACE}"

CLASSIC_CAN_LENGTHS = tuple(range(9))
CAN_FD_LENGTHS = (0, 1, 2, 3, 4, 5, 6, 7, 8, 12, 16, 20, 24, 32, 48, 64)
SOMEIP_E2E_HEADER_BITS = 64  # Request ID .. Return Code precede the payload in the protected data
SECOC_TRAILER_BYTES = 4  # 8-bit truncated freshness + 24-bit truncated MAC (Profile 1)
SECOC_TRUNCATED_FRESHNESS_BITS = 8
SECOC_TRUNCATED_MAC_BITS = 24
AES128_KEY_HEX = 32
MAX_SIGNALS = 65535
E2E_P11_MAX_DATA_LENGTH_BITS = 256  # [PRS_E2E_00893]; the codec enforces the same bound (e2e_p11.cpp)
E2E_P05_MAX_DATA_LENGTH_BITS = 4096 * 8  # codec bound (e2e_p05.cpp kMaxDataLengthBits)

ERROR_CODES: Mapping[str, str] = {
    "XCV-E001": "input is malformed",
    "XCV-E002": "profile payload missing, duplicated, misplaced or not targeting its Deployment",
    "XCV-E003": "profile payload violates the Profile schema",
    "XCV-E010": "route does not name a System flow",
    "XCV-E011": "network does not name a System network",
    "XCV-E012": "link does not name a System link",
    "XCV-E013": "protocol reference does not name a System protocol",
    "XCV-E014": "node does not name a declared node",
    "XCV-E015": "realized network has no Deployment networkBinding to the vehicle Profile",
    "XCV-E016": "route is declared on a different network",
    "XCV-E020": "identifier is not unique in its scope",
    "XCV-E021": "E2E Data ID is not unique on its network",
    "XCV-E022": "SecOC Data ID is not unique on its network",
    "XCV-E030": "DBC file unreadable, path not admitted, or digest mismatch",
    "XCV-E031": "DBC syntax error",
    "XCV-E032": "DBC construct is not supported (multiplexing, float signals)",
    "XCV-E033": "frame is not defined in the bus DBC",
    "XCV-E034": "frame names an unknown bus",
    "XCV-E035": "eventgroup names an unknown event",
    "XCV-E040": "frame length is not valid for its CAN format or bus",
    "XCV-E041": "signal does not fit in the frame or payload",
    "XCV-E042": "signals overlap",
    "XCV-E043": "E2E header does not fit in the protected data",
    "XCV-E044": "E2E header overlaps a signal or itself",
    "XCV-E045": "SecOC trailer does not fit or overlaps protected content",
    "XCV-E048": "E2E dataScope applies only to SOME/IP events and methods",
    "XCV-E049": "protocol signal is unknown or does not match its E2E field or SecOC trailer",
    "XCV-E046": "E2E offset is not aligned for its profile",
    "XCV-E047": "E2E Data ID is outside the range of its Data ID mode",
    "XCV-E050": "key reference does not name a declared key",
    "XCV-E051": "key purpose does not match its use",
    "XCV-E052": "key material is not a 128-bit key",
    "XCV-E061": "SOME/IP-SD configuration missing or inconsistent",
    "XCV-E062": "protocol reference required by a declared binding is missing",
    "XCV-E070": "taprio schedule is inconsistent",
    "XCV-E071": "PRP slaves are inconsistent",
    "XCV-E072": "VLAN configuration is inconsistent",
    "XCV-E073": "MACsec configuration is inconsistent",
    "XCV-E074": "gPTP configuration is inconsistent",
    "XCV-E075": "veth attachment or bridge is inconsistent",
    "XCV-E076": "derived interface name exceeds 15 characters or collides",
    "XCV-E077": "redirect housing attachment is malformed",
    "XCV-E078": "E2E Profile 11 protected data exceeds 256 bits",
    "XCV-E079": "E2E Profile 5 protected data exceeds the codec maximum",
    "XCV-E080": "compile bound exceeded",
}

_CXX_NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


# --------------------------------------------------------------------------------------
# Errors
# --------------------------------------------------------------------------------------


@dataclass(frozen=True, order=True)
class XcvError:
    """One rejection: stable code, JSON pointer within the Deployment resource, message."""

    code: str
    pointer: str
    message: str

    def to_data(self) -> dict[str, str]:
        return {"code": self.code, "pointer": self.pointer, "message": self.message}

    def __str__(self) -> str:
        return f"{self.code} {self.pointer}: {self.message}"


class XcvRejected(Exception):
    """Compilation rejected with one or more classified errors (sorted, de-duplicated)."""

    def __init__(self, errors: Sequence[XcvError]) -> None:
        self.errors = tuple(sorted(set(errors)))
        super().__init__("; ".join(str(error) for error in self.errors))

    @property
    def codes(self) -> tuple[str, ...]:
        return tuple(sorted({error.code for error in self.errors}))


class _Collector:
    def __init__(self) -> None:
        self.errors: list[XcvError] = []

    def add(self, code: str, pointer: str, message: str) -> None:
        if code not in ERROR_CODES:  # pragma: no cover - programming error guard
            raise AssertionError(code)
        self.errors.append(XcvError(code, pointer, message))

    def raise_if_any(self) -> None:
        if self.errors:
            raise XcvRejected(self.errors)


# --------------------------------------------------------------------------------------
# Canonical form and digest
# --------------------------------------------------------------------------------------


def canonical_bytes(value: Any) -> bytes:
    """Canonical UTF-8 JSON: sorted keys, compact separators, no NaN/Infinity."""

    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def compute_digest(table: Mapping[str, Any]) -> str:
    """``sha256:<hex>`` over the canonical document without its ``digest`` member."""

    body = {key: value for key, value in table.items() if key != "digest"}
    return "sha256:" + hashlib.sha256(canonical_bytes(body)).hexdigest()


# --------------------------------------------------------------------------------------
# Profile schema
# --------------------------------------------------------------------------------------


def _default_profile_schema_path() -> Path:
    try:
        from importlib.resources import files

        packaged = files("xverse_xdl").joinpath("profiles", PROFILE_SCHEMA_FILE)
        if packaged.is_file():
            return Path(str(packaged))
    except (ModuleNotFoundError, FileNotFoundError, NotADirectoryError):  # pragma: no cover
        pass
    return Path(__file__).resolve().parents[2] / "xdl" / "profiles" / PROFILE_SCHEMA_FILE


def load_profile_schema(path: str | Path | None = None) -> dict[str, Any]:
    """Read the Profile schema (default: the packaged/bundled v0.1 schema)."""

    schema_path = Path(path) if path is not None else _default_profile_schema_path()
    value = json.loads(schema_path.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or value.get("$id") != PROFILE_SCHEMA_ID:
        raise ValueError(f"{schema_path} is not the {PROFILE_NAMESPACE} v0.1 Profile schema")
    return value


# --------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------


def _list(value: Any) -> list[Any]:
    return list(value) if isinstance(value, (list, tuple)) else []


def _content(resource: Mapping[str, Any]) -> Mapping[str, Any]:
    content = resource.get("content")
    return content if isinstance(content, Mapping) else {}


def _ids(resource: Mapping[str, Any], collection: str) -> dict[str, Mapping[str, Any]]:
    return {
        str(item["id"]): item
        for item in _list(_content(resource).get(collection))
        if isinstance(item, Mapping) and isinstance(item.get("id"), str)
    }


def signal_bits(start_bit: int, length: int, byte_order: str) -> list[int]:
    """Occupied bit positions in DBC numbering (byte*8 + bit, LSB = 0)."""

    if byte_order == "intel":
        return [start_bit + index for index in range(length)]
    bits: list[int] = []
    position = start_bit
    for _ in range(length):
        bits.append(position)
        position = position + 15 if position % 8 == 0 else position - 1
    return bits


def _ipv4_octets(text: str) -> tuple[int, int, int, int]:
    parts = tuple(int(part) for part in text.split("."))
    return parts  # type: ignore[return-value]


def _float(value: Any) -> float:
    result = float(value)
    if not math.isfinite(result):  # pragma: no cover - schema and DBC parser reject this
        raise ValueError("non-finite number")
    return result


# --------------------------------------------------------------------------------------
# Graph input
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Graph:
    deployment: Mapping[str, Any]
    system: Mapping[str, Any]
    profile: Mapping[str, Any]
    payload: Mapping[str, Any]
    source: str | None


def _resources(document: Any, errors: _Collector) -> list[Mapping[str, Any]]:
    if isinstance(document, Mapping):
        resources = document.get("resources")
    elif isinstance(document, (list, tuple)):
        resources = document
    else:
        resources = None
    if not isinstance(resources, (list, tuple)) or not all(isinstance(item, Mapping) for item in resources):
        errors.add("XCV-E001", "", "input must be a normalized graph {\"resources\": [...]}")
        errors.raise_if_any()
    for index, resource in enumerate(resources):
        identity = resource.get("identity")
        if not isinstance(identity, Mapping) or not all(
            isinstance(identity.get(key), str) for key in ("apiVersion", "kind", "namespace", "name")
        ):
            errors.add("XCV-E001", f"/resources/{index}/identity", "resource identity is malformed")
    errors.raise_if_any()
    return list(resources)


def _same_identity(reference: Any, resource: Mapping[str, Any], kind: str) -> bool:
    identity = resource["identity"]
    return (
        isinstance(reference, Mapping)
        and reference.get("apiVersion") == identity["apiVersion"]
        and reference.get("kind") == kind == identity["kind"]
        and reference.get("namespace") == identity["namespace"]
        and reference.get("name") == identity["name"]
    )


def _select(document: Any, errors: _Collector) -> _Graph:
    resources = _resources(document, errors)
    carriers: list[tuple[Mapping[str, Any], Mapping[str, Any]]] = []
    for resource in resources:
        extensions = resource.get("extensions")
        entry = extensions.get(PROFILE_NAMESPACE) if isinstance(extensions, Mapping) else None
        if not isinstance(entry, Mapping):
            continue
        for record in _list(entry.get("payloads")):
            if not isinstance(record, Mapping):
                errors.add("XCV-E002", "", "profile payload record must be an object")
                continue
            pointer = record.get("pointer")
            if resource["identity"]["kind"] != "Deployment" or pointer != PAYLOAD_POINTER:
                errors.add("XCV-E002", str(pointer),
                           "the vehicle payload must be attached at a Deployment's resource-level extensions")
                continue
            carriers.append((resource, record))
    errors.raise_if_any()
    if len(carriers) != 1:
        errors.add("XCV-E002", PAYLOAD_POINTER,
                   f"exactly one vehicle payload is required in the graph (found {len(carriers)})")
        errors.raise_if_any()
    deployment, record = carriers[0]
    payload = record.get("value")
    if not isinstance(payload, Mapping):
        errors.add("XCV-E003", PAYLOAD_POINTER, "expected object")
        errors.raise_if_any()
    profiles = [
        resource for resource in resources
        if resource["identity"]["kind"] == "Profile"
        and _content(resource).get("extensionNamespace") == PROFILE_NAMESPACE
    ]
    if len(profiles) != 1:
        errors.add("XCV-E002", PAYLOAD_POINTER,
                   f"exactly one Profile owning {PROFILE_NAMESPACE} is required (found {len(profiles)})")
    elif _content(profiles[0]).get("schemaRef") != PROFILE_SCHEMA_ID:
        errors.add("XCV-E002", PAYLOAD_POINTER, f"the Profile schemaRef must be {PROFILE_SCHEMA_ID}")
    system_ref = _content(deployment).get("systemRef")
    systems = [resource for resource in resources if _same_identity(system_ref, resource, "System")]
    if len(systems) != 1:
        errors.add("XCV-E002", "/spec/systemRef", "the Deployment systemRef must resolve to one System in the graph")
    errors.raise_if_any()
    source = None
    source_map = deployment.get("sourceMap")
    if isinstance(source_map, Mapping):
        location = source_map.get("") or next(iter(source_map.values()), None)
        if isinstance(location, Mapping) and isinstance(location.get("source"), str):
            source = location["source"]
    return _Graph(deployment, systems[0], profiles[0], payload, source)


# --------------------------------------------------------------------------------------
# DBC loading
# --------------------------------------------------------------------------------------


DbcReader = Callable[[str], bytes]


def _file_reader(root: Path) -> DbcReader:
    resolved_root = root.resolve()

    def read(relative: str) -> bytes:
        candidate = (resolved_root / relative).resolve()
        if resolved_root not in candidate.parents:
            raise PermissionError("DBC path escapes the DBC root")
        return candidate.read_bytes()

    return read


def _load_dbc(path: str, digest: str, reader: DbcReader, pointer: str, errors: _Collector) -> DbcFile | None:
    pure = PurePosixPath(path)
    if pure.is_absolute() or ".." in pure.parts:
        errors.add("XCV-E030", pointer + "/path", "DBC path must be relative without '..' segments")
        return None
    try:
        raw = reader(path)
    except (OSError, PermissionError) as error:
        errors.add("XCV-E030", pointer + "/path", f"DBC file cannot be read: {error.__class__.__name__}")
        return None
    actual = hashlib.sha256(raw).hexdigest()
    if actual != digest:
        errors.add("XCV-E030", pointer + "/sha256", f"DBC sha256 mismatch (file has {actual})")
        return None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = raw.decode("cp1252")
        except UnicodeDecodeError:  # pragma: no cover - cp1252 decodes almost everything
            errors.add("XCV-E031", pointer + "/path", "DBC is neither UTF-8 nor cp1252 text")
            return None
    try:
        return parse_dbc(text)
    except DbcError as error:
        errors.add(error.code, pointer + "/path", f"{path}: {error.message}")
        return None


# --------------------------------------------------------------------------------------
# Layout checks
# --------------------------------------------------------------------------------------


def _signal_data(signal: Any) -> dict[str, Any]:
    return {
        "name": signal.name,
        "startBit": signal.start_bit,
        "length": signal.length,
        "byteOrder": signal.byte_order,
        "signed": signal.signed,
        "factor": _float(signal.factor),
        "offset": _float(signal.offset),
        "min": _float(signal.minimum),
        "max": _float(signal.maximum),
        "unit": signal.unit,
    }


def _e2e_fields(e2e: Mapping[str, Any]) -> list[tuple[str, int, int]]:
    """(member, offset, width) of every E2E header field in protected-data bit coordinates."""

    if e2e["profile"] == "P05":
        return [("offsetBits", e2e["offsetBits"], 24)]
    fields = [("crcOffsetBits", e2e["crcOffsetBits"], 8), ("counterOffsetBits", e2e["counterOffsetBits"], 4)]
    if e2e.get("dataIdMode") == "nibble":
        fields.append(("nibbleOffsetBits", e2e["nibbleOffsetBits"], 4))
    return fields


def _check_layout(
    *,
    pointer: str,
    signals: list[dict[str, Any]],
    signals_pointer: Callable[[int], str],
    total_bytes: int | None,
    e2e: Mapping[str, Any] | None,
    secoc: Mapping[str, Any] | None,
    header_bits: int,
    errors: _Collector,
    protocol_signals: frozenset[str] = frozenset(),
) -> int | None:
    """Validate signals, E2E header and SecOC trailer; return the authentic length in bytes."""

    authentic = total_bytes
    if secoc is not None and total_bytes is not None:
        authentic = total_bytes - SECOC_TRAILER_BYTES
        if authentic < 0:
            errors.add("XCV-E045", pointer + "/secoc", f"a {SECOC_TRAILER_BYTES}-byte SecOC trailer does not fit in {total_bytes} byte(s)")
            authentic = None
    occupied: dict[int, str] = {}
    # DBC files commonly declare the E2E CRC/counter and SecOC fields as signals. A signal the binding
    # names in protocolSignals is protocol-managed when it exactly covers one E2E header field or lies
    # wholly in the SecOC trailer: the E2E/SecOC layer writes it, so it is exempt from the overlap
    # checks and marked "managedBy" in the binding table. Unlisted signals are checked as data.
    e2e_spans = ([frozenset(range(offset - header_bits, offset - header_bits + width))
                  for _member, offset, width in _e2e_fields(e2e)] if e2e is not None else [])
    if e2e is not None and e2e["profile"] == "P05":  # P05 CRC (16 bits) and counter (8 bits) as separate signals
        base = e2e["offsetBits"] - header_bits
        e2e_spans += [frozenset(range(base, base + 16)), frozenset(range(base + 16, base + 24))]
    for index, signal in enumerate(signals):
        bits = signal_bits(signal["startBit"], signal["length"], signal["byteOrder"])
        if total_bytes is not None and any(bit < 0 or bit >= total_bytes * 8 for bit in bits):
            errors.add("XCV-E041", signals_pointer(index), f"signal {signal['name']} exceeds {total_bytes} byte(s)")
            continue
        if signal["name"] in protocol_signals:
            if frozenset(bits) in e2e_spans:
                signal["managedBy"] = "e2e"
            elif authentic is not None and secoc is not None and bits and all(bit >= authentic * 8 for bit in bits):
                signal["managedBy"] = "secoc"
            else:
                errors.add("XCV-E049", signals_pointer(index),
                           f"protocol signal {signal['name']} covers neither exactly one E2E field nor only the SecOC trailer")
            continue
        if authentic is not None and any(bit >= authentic * 8 for bit in bits):
            errors.add("XCV-E045", signals_pointer(index), f"signal {signal['name']} overlaps the SecOC trailer")
            continue
        for bit in bits:
            other = occupied.get(bit)
            if other is not None:
                errors.add("XCV-E042", signals_pointer(index), f"signal {signal['name']} overlaps {other}")
                break
        for bit in bits:
            occupied.setdefault(bit, signal["name"])
    if e2e is not None:
        e2e_pointer = pointer + "/e2e"
        fields = _e2e_fields(e2e)
        for member, offset, width in fields:
            aligned = 8 if member in ("offsetBits", "crcOffsetBits") else 4
            if offset % aligned:
                errors.add("XCV-E046", f"{e2e_pointer}/{member}", f"{member} must be a multiple of {aligned}")
        if e2e["profile"] == "P11" and e2e.get("dataIdMode") == "nibble" and e2e["dataId"] > 0x0FFF:
            errors.add("XCV-E047", e2e_pointer + "/dataId", "P11 nibble mode admits Data IDs up to 0x0FFF")
        used: dict[int, str] = {}
        for member, offset, width in fields:
            span = range(offset, offset + width)
            if offset < header_bits:
                errors.add("XCV-E043", f"{e2e_pointer}/{member}", f"{member} overlaps the {header_bits}-bit SOME/IP header part of the protected data")
                continue
            if authentic is not None and offset + width > header_bits + authentic * 8:
                errors.add("XCV-E043", f"{e2e_pointer}/{member}", f"E2E field at bit {offset} does not fit in {authentic} authentic byte(s)")
                continue
            if any(bit in used for bit in span):
                errors.add("XCV-E044", f"{e2e_pointer}/{member}", "E2E header fields overlap each other")
            for bit in span:
                used[bit] = member
                name = occupied.get(bit - header_bits)
                if name is not None:
                    errors.add("XCV-E044", f"{e2e_pointer}/{member}", f"E2E header overlaps signal {name}")
                    break
        # RF-007: the protected-data length (DataLength) must be one the codec accepts.
        if authentic is not None:
            data_bits = header_bits + authentic * 8
            if e2e["profile"] == "P11" and data_bits > E2E_P11_MAX_DATA_LENGTH_BITS:
                errors.add("XCV-E078", e2e_pointer + "/profile",
                           f"P11 DataLength {data_bits} bits exceeds {E2E_P11_MAX_DATA_LENGTH_BITS} (PRS_E2E_00893)")
            elif e2e["profile"] == "P05" and data_bits > E2E_P05_MAX_DATA_LENGTH_BITS:
                errors.add("XCV-E079", e2e_pointer + "/profile",
                           f"P05 DataLength {data_bits} bits exceeds the codec maximum {E2E_P05_MAX_DATA_LENGTH_BITS}")
    return authentic


def _someip_header_bits(e2e: Mapping[str, Any] | None) -> int:
    """Bits of SOME/IP header in the protected data: 64 (PRS), or 0 for the declared payload-only scope."""
    return 0 if e2e is not None and e2e.get("dataScope") == "payload" else SOMEIP_E2E_HEADER_BITS


def _e2e_canonical(e2e: Mapping[str, Any] | None, data_length_bits: int | None) -> dict[str, Any] | None:
    if e2e is None:
        return None
    if e2e.get("dataScope") == "payload":  # emitted only for the deviation, keeping PRS-conformant digests stable
        return {**_e2e_canonical({k: v for k, v in e2e.items() if k != "dataScope"}, data_length_bits),
                "dataScope": "payload"}
    if e2e["profile"] == "P05":
        return {
            "profile": "P05", "dataId": e2e["dataId"], "offsetBits": e2e["offsetBits"],
            "maxDeltaCounter": e2e["maxDeltaCounter"], "dataLengthBits": data_length_bits,
        }
    return {
        "profile": "P11", "dataId": e2e["dataId"], "dataIdMode": e2e["dataIdMode"],
        "crcOffsetBits": e2e["crcOffsetBits"], "counterOffsetBits": e2e["counterOffsetBits"],
        "nibbleOffsetBits": e2e.get("nibbleOffsetBits") if e2e["dataIdMode"] == "nibble" else None,
        "maxDeltaCounter": e2e["maxDeltaCounter"], "dataLengthBits": data_length_bits,
    }


def _secoc_canonical(secoc: Mapping[str, Any] | None, authentic: int | None) -> dict[str, Any] | None:
    if secoc is None:
        return None
    return {
        "profile": 1, "dataId": secoc["dataId"], "keyId": secoc["keyId"],
        "freshnessValueBits": secoc.get("freshnessValueBits", 64),
        "truncatedFreshnessBits": SECOC_TRUNCATED_FRESHNESS_BITS,
        "truncatedMacBits": SECOC_TRUNCATED_MAC_BITS,
        "authenticLengthBytes": authentic,
    }


# --------------------------------------------------------------------------------------
# Compilation
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class CompileResult:
    """Validated canonical binding table, its bytes and the generated C++ header."""

    table: dict[str, Any]
    table_bytes: bytes
    header: str
    name: str

    @property
    def digest(self) -> str:
        return self.table["digest"]


def compile_binding_table(
    document: Any,
    *,
    name: str,
    dbc_root: str | Path | None = None,
    dbc_reader: DbcReader | None = None,
    profile_schema: Mapping[str, Any] | None = None,
) -> CompileResult:
    """Validate the vehicle payload of a normalized graph and emit table + header.

    @param document Normalized graph ``{"resources": [...]}`` (``xdl normalize`` output).
    @param name C++ namespace leaf and header stem (``[a-z_][a-z0-9_]*``).
    @param dbc_root Directory against which relative DBC paths resolve.
    @param dbc_reader Optional reader for relative DBC paths (overrides ``dbc_root``).
    @param profile_schema Optional Profile schema mapping (default: bundled v0.1 schema).
    @raises XcvRejected With every classified error found.
    """

    errors = _Collector()
    if not isinstance(name, str) or not _CXX_NAME.match(name):
        errors.add("XCV-E001", "", "name must match [a-z_][a-z0-9_]{0,62}")
        errors.raise_if_any()
    graph = _select(copy.deepcopy(document), errors)
    schema = profile_schema if profile_schema is not None else load_profile_schema()
    for pointer, message in schema_errors(schema, graph.payload):
        errors.add("XCV-E003", PAYLOAD_POINTER + (pointer if pointer != "/" else ""), message)
    errors.raise_if_any()
    target = graph.payload["target"]
    identity = graph.deployment["identity"]
    if (target["namespace"], target["name"]) != (identity["namespace"], identity["name"]) or (
        "version" in target and target["version"] != graph.deployment.get("revision")
    ):
        errors.add("XCV-E002", PAYLOAD_POINTER + "/target", "payload target must name its carrying Deployment")
        errors.raise_if_any()
    if dbc_reader is None:
        root = Path(dbc_root) if dbc_root is not None else (
            Path(graph.source).parent if graph.source else Path.cwd()
        )
        dbc_reader = _file_reader(root)
    table = _build(graph, dbc_reader, errors)
    errors.raise_if_any()
    table["digest"] = compute_digest(table)
    table_bytes = canonical_bytes(table) + b"\n"
    return CompileResult(table, table_bytes, emit_header(table, name), name)


def _build(graph: _Graph, reader: DbcReader, errors: _Collector) -> dict[str, Any]:
    payload = graph.payload
    P = PAYLOAD_POINTER
    system = graph.system
    flows = _ids(system, "flows")
    networks = _ids(system, "networks")
    links = _ids(system, "links")
    protocols = _ids(system, "protocols")
    system_nodes = _ids(system, "nodes")
    deployment_content = _content(graph.deployment)
    bound_networks = set()
    for binding in _list(deployment_content.get("networkBindings")):
        if not isinstance(binding, Mapping) or not isinstance(binding.get("logicalNetworkRef"), Mapping):
            continue
        reference = dict(binding["logicalNetworkRef"])
        element = reference.pop("element", None)
        if _same_identity(reference, system, "System") and _same_identity(binding.get("profileRef"), graph.profile, "Profile"):
            bound_networks.add(element)

    routes_seen: dict[str, str] = {}

    def route_ref(route: Any, pointer: str, network: str | None) -> None:
        if route is None:
            return
        if route not in flows:
            errors.add("XCV-E010", pointer, f"route {route!r} is not a System flow id")
            return
        if route in routes_seen:
            errors.add("XCV-E020", pointer, f"route {route!r} is already bound at {routes_seen[route]}")
        else:
            routes_seen[route] = pointer
        declared = flows[route].get("networkId")
        if network is not None and declared is not None and declared != network:
            errors.add("XCV-E016", pointer, f"route {route!r} is declared on network {declared!r}, not {network!r}")

    def realized_network(network: str, pointer: str) -> None:
        if network not in networks:
            errors.add("XCV-E011", pointer, f"network {network!r} is not a System network id")
        elif network not in bound_networks:
            errors.add("XCV-E015", pointer, f"network {network!r} has no Deployment networkBinding to the {PROFILE_NAMESPACE} Profile")

    def unique(seen: dict[Any, str], key: Any, pointer: str, label: str, code: str = "XCV-E020") -> None:
        if key in seen:
            errors.add(code, pointer, f"{label} is not unique (also at {seen[key]})")
        else:
            seen[key] = pointer

    # Protocol references ------------------------------------------------------------
    protocol_refs = dict(payload.get("protocolRefs", {}))
    for member, value in sorted(protocol_refs.items()):
        if value not in protocols:
            errors.add("XCV-E013", f"{P}/protocolRefs/{member}", f"protocol {value!r} is not a System protocol id")
    for member, collection in (("canFd", "canBuses"), ("someip", "someipServices")):
        if _list(payload.get(collection)) and member not in protocol_refs:
            errors.add("XCV-E062", f"{P}/protocolRefs", f"protocolRefs.{member} is required when {collection} is declared")
    if _list(payload.get("ethernet", {}).get("links")) and "ethernet" not in protocol_refs:
        errors.add("XCV-E062", f"{P}/protocolRefs", "protocolRefs.ethernet is required when ethernet.links is declared")

    # Keys -----------------------------------------------------------------------------
    keys: dict[str, Mapping[str, Any]] = {}
    key_seen: dict[Any, str] = {}
    out_keys: list[dict[str, Any]] = []
    for index, key in enumerate(_list(payload.get("keys"))):
        pointer = f"{P}/keys/{index}"
        unique(key_seen, key["id"], pointer + "/id", f"key id {key['id']!r}")
        keys[key["id"]] = key
        if len(key["material"]["hex"]) != AES128_KEY_HEX:
            errors.add("XCV-E052", pointer + "/material/hex", "key material must be 32 hex digits (128-bit)")
        out_keys.append({"id": key["id"], "purpose": key["purpose"], "material": {"hex": key["material"]["hex"]}})

    def key_ref(key_id: str, purpose: str, pointer: str) -> None:
        key = keys.get(key_id)
        if key is None:
            errors.add("XCV-E050", pointer, f"key {key_id!r} is not declared in keys")
        elif key["purpose"] != purpose:
            errors.add("XCV-E051", pointer, f"key {key_id!r} has purpose {key['purpose']!r}, expected {purpose!r}")

    # Nodes ----------------------------------------------------------------------------
    nodes: dict[str, Mapping[str, Any]] = {}
    node_seen: dict[Any, str] = {}
    out_nodes: list[dict[str, Any]] = []
    for index, node in enumerate(_list(payload.get("nodes"))):
        pointer = f"{P}/nodes/{index}"
        unique(node_seen, node["id"], pointer + "/id", f"node id {node['id']!r}")
        if node["id"] not in system_nodes:
            errors.add("XCV-E014", pointer + "/id", f"node {node['id']!r} is not a System node id")
        nodes[node["id"]] = node
        out_nodes.append({"id": node["id"], "kind": node["kind"], "ipv4": sorted(node["ipv4"]), "vlans": sorted(node["vlans"])})

    def node_ref(node_id: str, pointer: str) -> None:
        if node_id not in nodes:
            errors.add("XCV-E014", pointer, f"node {node_id!r} is not declared in the payload nodes")

    # CAN buses ------------------------------------------------------------------------
    buses: dict[str, Mapping[str, Any]] = {}
    dbcs: dict[str, DbcFile | None] = {}
    bus_seen: dict[Any, str] = {}
    interface_seen: dict[Any, str] = {}
    out_buses: list[dict[str, Any]] = []
    hub_devices: dict[Any, str] = {}
    for index, bus in enumerate(_list(payload.get("canBuses"))):
        pointer = f"{P}/canBuses/{index}"
        unique(bus_seen, bus["id"], pointer + "/id", f"bus id {bus['id']!r}")
        unique(interface_seen, bus["interface"], pointer + "/interface", f"bus interface {bus['interface']!r}")
        realized_network(bus["network"], pointer + "/network")
        for i, node_id in enumerate(_list(bus.get("nodes"))):
            node_ref(node_id, f"{pointer}/nodes/{i}")
            hub_side = f"vx-{bus['id']}-{node_id}"
            if len(hub_side) > 15:
                errors.add("XCV-E076", f"{pointer}/nodes/{i}", f"hub-side vxcan name {hub_side!r} exceeds 15 characters; use shorter bus/node ids")
            unique(hub_devices, hub_side, f"{pointer}/nodes/{i}", f"hub-side device {hub_side!r}")
        if bus["brs"] and not bus["fd"]:
            errors.add("XCV-E040", pointer + "/brs", "bit-rate switching requires a CAN FD bus")
        buses[bus["id"]] = bus
        dbcs[bus["id"]] = _load_dbc(bus["dbc"]["path"], bus["dbc"]["sha256"], reader, pointer + "/dbc", errors)
        out_buses.append({
            "id": bus["id"], "network": bus["network"], "interface": bus["interface"],
            "fd": bus["fd"], "brs": bus["brs"], "nodes": sorted(_list(bus.get("nodes"))),
            "dbc": {"path": bus["dbc"]["path"], "sha256": bus["dbc"]["sha256"]},
        })

    e2e_ids: dict[Any, str] = {}
    secoc_ids: dict[Any, str] = {}
    signal_total = 0

    # CAN frames -----------------------------------------------------------------------
    frame_seen: dict[Any, str] = {}
    frame_name_seen: dict[Any, str] = {}
    out_frames: list[dict[str, Any]] = []
    for index, frame in enumerate(_list(payload.get("canFrames"))):
        pointer = f"{P}/canFrames/{index}"
        bus = buses.get(frame["bus"])
        if bus is None:
            errors.add("XCV-E034", pointer + "/bus", f"bus {frame['bus']!r} is not declared in canBuses")
            continue
        route_ref(frame["route"], pointer + "/route", bus["network"])
        unique(frame_name_seen, (bus["id"], frame["frame"]), pointer + "/frame", f"frame {frame['frame']!r} on bus {bus['id']!r}")
        dbc = dbcs.get(bus["id"])
        if dbc is None:
            continue
        message = dbc.messages.get(frame["frame"])
        if message is None:
            errors.add("XCV-E033", pointer + "/frame", f"frame {frame['frame']!r} is not defined in {bus['dbc']['path']}")
            continue
        unique(frame_seen, (bus["id"], message.can_id, message.extended), pointer + "/frame",
               f"CAN id 0x{message.can_id:X} on bus {bus['id']!r}")
        unsupported = [s.name for s in message.signals if s.multiplexing is not None]
        if unsupported or dbc.extended_multiplexing:
            errors.add("XCV-E032", pointer + "/frame", f"multiplexed signals are not supported in v0.1 ({', '.join(unsupported) or 'SG_MUL_VAL_'})")
            continue
        floats = [s.name for s in message.signals if s.value_type != 0]
        if floats:
            errors.add("XCV-E032", pointer + "/frame", f"IEEE float signals are not supported in v0.1 ({', '.join(floats)})")
            continue
        fd = message.fd if message.fd is not None else frame.get("fd", bus["fd"])
        if message.fd is not None and "fd" in frame and frame["fd"] != message.fd:
            errors.add("XCV-E040", pointer + "/fd", "fd contradicts the DBC VFrameFormat attribute")
        brs = frame.get("brs", message.brs if message.brs is not None else (bus["brs"] and fd))
        allowed = CAN_FD_LENGTHS if fd else CLASSIC_CAN_LENGTHS
        if message.length not in allowed:
            errors.add("XCV-E040", pointer + "/frame", f"length {message.length} is not a valid {'CAN FD' if fd else 'classic CAN'} length")
        if fd and not bus["fd"]:
            errors.add("XCV-E040", pointer + "/frame", f"CAN FD frame on classic bus {bus['id']!r}")
        if brs and not fd:
            errors.add("XCV-E040", pointer + "/brs", "bit-rate switching requires a CAN FD frame")
        signals = [_signal_data(signal) for signal in message.signals]
        signal_total += len(signals)
        e2e = frame.get("e2e")
        secoc = frame.get("secoc")
        if e2e is not None and "dataScope" in e2e:
            errors.add("XCV-E048", pointer + "/e2e/dataScope", "dataScope applies only to SOME/IP")
        protocol_signals = frozenset(frame.get("protocolSignals", ()))
        known_signals = {signal["name"] for signal in signals}
        for i, name in enumerate(frame.get("protocolSignals", ())):
            if name not in known_signals:
                errors.add("XCV-E049", f"{pointer}/protocolSignals/{i}", f"frame {message.name} has no signal {name!r}")
        authentic = _check_layout(
            pointer=pointer, signals=signals,
            signals_pointer=lambda i, p=pointer: f"{p}/frame",  # DBC signals: point at the bound frame
            total_bytes=message.length, e2e=e2e, secoc=secoc, header_bits=0, errors=errors,
            protocol_signals=protocol_signals,
        )
        if e2e is not None:
            unique(e2e_ids, (bus["network"], e2e["dataId"]), pointer + "/e2e/dataId", f"E2E Data ID {e2e['dataId']} on network {bus['network']!r}", "XCV-E021")
        if secoc is not None:
            key_ref(secoc["keyId"], "secoc", pointer + "/secoc/keyId")
            unique(secoc_ids, (bus["network"], secoc["dataId"]), pointer + "/secoc/dataId", f"SecOC Data ID {secoc['dataId']} on network {bus['network']!r}", "XCV-E022")
        cycle = frame["cycleMs"] if "cycleMs" in frame else message.cycle_ms
        out_frames.append({
            "route": frame["route"], "bus": bus["id"], "name": message.name, "canId": message.can_id,
            "extended": message.extended, "fd": bool(fd), "brs": bool(brs), "length": message.length,
            "cycleMs": cycle, "sender": message.sender,
            "signals": sorted(signals, key=lambda s: (s["startBit"], s["name"])),
            "e2e": _e2e_canonical(e2e, authentic * 8 if authentic is not None else None),
            "secoc": _secoc_canonical(secoc, authentic),
        })
    # SOME/IP services ------------------------------------------------------------------
    services = _list(payload.get("someipServices"))
    service_seen: dict[Any, str] = {}
    service_name_seen: dict[Any, str] = {}
    out_services: list[dict[str, Any]] = []
    for s_index, service in enumerate(services):
        pointer = f"{P}/someipServices/{s_index}"
        unique(service_seen, (service["serviceId"], service["instanceId"]), pointer + "/serviceId",
               f"service 0x{service['serviceId']:04X} instance 0x{service['instanceId']:04X}")
        unique(service_name_seen, service["name"], pointer + "/name", f"service name {service['name']!r}")
        node_ref(service["provider"], pointer + "/provider")
        event_seen: dict[Any, str] = {}
        event_names: dict[str, str] = {}
        out_events: list[dict[str, Any]] = []
        for e_index, event in enumerate(_list(service.get("events"))):
            e_pointer = f"{pointer}/events/{e_index}"
            unique(event_seen, event["eventId"], e_pointer + "/eventId", f"event id 0x{event['eventId']:04X}")
            unique(event_names, event["name"], e_pointer + "/name", f"event name {event['name']!r}")
            route_ref(event["route"], e_pointer + "/route", None)
            body = event["payload"]
            opaque = "opaqueBytes" in body
            length = body["opaqueBytes"] if opaque else body["lengthBytes"]
            signals = [dict(signal) for signal in _list(body.get("signals"))]
            for signal in signals:
                for member in ("factor", "offset", "min", "max"):
                    signal[member] = _float(signal[member])
            signal_total += len(signals)
            sig_names: dict[Any, str] = {}
            for i, signal in enumerate(signals):
                unique(sig_names, signal["name"], f"{e_pointer}/payload/signals/{i}/name", f"signal name {signal['name']!r}")
            e2e = event.get("e2e")
            secoc = event.get("secoc")
            header_bits = _someip_header_bits(e2e)
            authentic = _check_layout(
                pointer=e_pointer, signals=signals,
                signals_pointer=lambda i, p=e_pointer: f"{p}/payload/signals/{i}",
                total_bytes=length, e2e=e2e, secoc=secoc, header_bits=header_bits, errors=errors,
            )
            if e2e is not None:
                unique(e2e_ids, ("someip", e2e["dataId"]), e_pointer + "/e2e/dataId", f"E2E Data ID {e2e['dataId']} on SOME/IP", "XCV-E021")
            if secoc is not None:
                key_ref(secoc["keyId"], "secoc", e_pointer + "/secoc/keyId")
                unique(secoc_ids, ("someip", secoc["dataId"]), e_pointer + "/secoc/dataId", f"SecOC Data ID {secoc['dataId']} on SOME/IP", "XCV-E022")
            data_bits = header_bits + authentic * 8 if authentic is not None else None
            out_events.append({
                "route": event["route"], "name": event["name"], "eventId": event["eventId"],
                "payload": {"lengthBytes": length, "opaque": opaque,
                            "signals": sorted(signals, key=lambda s: (s["startBit"], s["name"]))},
                "e2e": _e2e_canonical(e2e, data_bits),
                "secoc": _secoc_canonical(secoc, authentic),
                "cycleMs": event.get("cycleMs"),
            })
        method_seen: dict[Any, str] = {}
        out_methods: list[dict[str, Any]] = []
        for m_index, method in enumerate(_list(service.get("methods"))):
            m_pointer = f"{pointer}/methods/{m_index}"
            unique(method_seen, method["methodId"], m_pointer + "/methodId", f"method id 0x{method['methodId']:04X}")
            unique(event_names, method["name"], m_pointer + "/name", f"method/event name {method['name']!r}")
            route_ref(method["route"], m_pointer + "/route", None)
            e2e = method.get("e2e")
            if e2e is not None:
                _check_layout(pointer=m_pointer, signals=[], signals_pointer=lambda i: m_pointer,
                              total_bytes=None, e2e=e2e, secoc=None, header_bits=_someip_header_bits(e2e),
                              errors=errors)
                unique(e2e_ids, ("someip", e2e["dataId"]), m_pointer + "/e2e/dataId", f"E2E Data ID {e2e['dataId']} on SOME/IP", "XCV-E021")
            out_methods.append({"route": method["route"], "name": method["name"], "methodId": method["methodId"],
                                "e2e": _e2e_canonical(e2e, None)})
        group_seen: dict[Any, str] = {}
        out_groups: list[dict[str, Any]] = []
        known_events = {event["name"] for event in _list(service.get("events"))}
        for g_index, group in enumerate(_list(service.get("eventgroups"))):
            g_pointer = f"{pointer}/eventgroups/{g_index}"
            unique(group_seen, group["id"], g_pointer + "/id", f"eventgroup id 0x{group['id']:04X}")
            for i, event_name in enumerate(group["events"]):
                if event_name not in known_events:
                    errors.add("XCV-E035", f"{g_pointer}/events/{i}", f"event {event_name!r} is not declared in this service")
            multicast = group.get("multicast")
            if multicast is not None and not 224 <= _ipv4_octets(multicast["ipv4"])[0] <= 239:
                errors.add("XCV-E061", g_pointer + "/multicast/ipv4", "eventgroup multicast address must be IPv4 multicast")
            out_groups.append({"id": group["id"], "events": sorted(group["events"]),
                               "multicast": dict(multicast) if multicast is not None else None})
        out_services.append({
            "name": service["name"], "serviceId": service["serviceId"], "instanceId": service["instanceId"],
            "majorVersion": service["majorVersion"], "minorVersion": service["minorVersion"],
            "provider": service["provider"], "unicast": dict(service["unicast"]),
            "eventgroups": sorted(out_groups, key=lambda g: g["id"]),
            "events": sorted(out_events, key=lambda e: e["eventId"]),
            "methods": sorted(out_methods, key=lambda m: m["methodId"]),
        })

    # SD ---------------------------------------------------------------------------------
    sd = payload.get("sd")
    if services and sd is None:
        errors.add("XCV-E061", P, "sd is required when someipServices is declared")
    if sd is not None:
        if sd["initialDelayMinMs"] > sd["initialDelayMaxMs"]:
            errors.add("XCV-E061", P + "/sd/initialDelayMinMs", "initialDelayMinMs exceeds initialDelayMaxMs")
        if not 224 <= _ipv4_octets(sd["multicastIpv4"])[0] <= 239:
            errors.add("XCV-E061", P + "/sd/multicastIpv4", "SD address must be IPv4 multicast")
        if sd["cyclicOfferDelayMs"] and sd["ttlSeconds"] * 1000 <= sd["cyclicOfferDelayMs"]:
            errors.add("XCV-E061", P + "/sd/ttlSeconds", "offer TTL must exceed the cyclic offer delay")

    # Ethernet links ---------------------------------------------------------------------
    out_links: list[dict[str, Any]] = []
    link_seen: dict[Any, str] = {}
    device_seen: dict[Any, str] = {}
    slave_seen: dict[Any, str] = {}
    gptp_seen: dict[Any, str] = {}
    sci_seen: dict[Any, str] = {}
    macsec_counter: dict[str, int] = {}
    attachments: list[tuple[int, Mapping[str, Any], str]] = []
    for index, link in enumerate(_list(payload.get("ethernet", {}).get("links"))):
        pointer = f"{P}/ethernet/links/{index}"
        unique(link_seen, link["id"], pointer + "/id", f"ethernet link id {link['id']!r}")
        node_ref(link["node"], pointer + "/node")
        system_link = links.get(link["link"])
        if system_link is None:
            errors.add("XCV-E012", pointer + "/link", f"link {link['link']!r} is not a System link id")
        else:
            realized_network(str(system_link.get("networkId")), pointer + "/link")
        node = nodes.get(link["node"], {})
        attachment = link.get("attachment")
        if attachment is not None:
            a_pointer = pointer + "/attachment"
            node_ref(attachment["peerNode"], a_pointer + "/peerNode")
            if attachment["peerNode"] == link["node"]:
                errors.add("XCV-E075", a_pointer + "/peerNode", "a veth attachment must reach another node")
            unique(hub_devices, attachment["peer"], a_pointer + "/peer", f"hub-side device {attachment['peer']!r}")
            if link.get("prp") is not None:
                errors.add("XCV-E075", a_pointer, "a PRP device cannot itself be a veth attachment; attach its slaves")
            attachments.append((index, link, a_pointer))
            vids = [vlan_entry["id"] for vlan_entry in _list(attachment.get("portVlans"))]
            if len(vids) != len(set(vids)):
                errors.add("XCV-E075", a_pointer + "/portVlans", "port VLAN ids must be unique")
            if sum(1 for v in _list(attachment.get("portVlans")) if v.get("pvid")) > 1:
                errors.add("XCV-E075", a_pointer + "/portVlans", "at most one port VLAN can be the pvid")
            taprio_declared = link.get("taprio")
            if taprio_declared is not None and attachment.get("txQueues", 1) < sum(q["count"] for q in taprio_declared["queues"]):
                errors.add("XCV-E070", pointer + "/taprio/queues", "taprio queues exceed attachment txQueues")
        vlan = link.get("vlan")
        top = link["interface"]
        if vlan is not None:
            top = f"{link['interface']}.{vlan['id']}"
            if len(top) > 15:
                errors.add("XCV-E072", pointer + "/vlan/id", f"VLAN device name {top!r} exceeds 15 characters")
            if vlan["id"] not in _list(node.get("vlans")):
                errors.add("XCV-E072", pointer + "/vlan/id", f"VLAN {vlan['id']} is not listed in node {link['node']!r} vlans")
        unique(device_seen, (link["node"], top), pointer + "/interface", f"device {top!r} on node {link['node']!r}")
        prp = link.get("prp")
        if prp is not None:
            if prp["slaveA"] == prp["slaveB"] or link["interface"] in (prp["slaveA"], prp["slaveB"]):
                errors.add("XCV-E071", pointer + "/prp", "PRP needs two distinct slaves different from the PRP device")
            for member in ("slaveA", "slaveB"):
                unique(slave_seen, (link["node"], prp[member]), f"{pointer}/prp/{member}", f"PRP slave {prp[member]!r} on node {link['node']!r}")
        macsec = link.get("macsec")
        macsec_name = None
        if macsec is not None:
            ordinal = macsec_counter.get(link["node"], 0)
            macsec_counter[link["node"]] = ordinal + 1
            macsec_name = macsec.get("name", f"macsec{ordinal}")
            unique(device_seen, (link["node"], macsec_name), pointer + "/macsec", f"device {macsec_name!r} on node {link['node']!r}")
            unique(sci_seen, macsec["sci"], pointer + "/macsec/sci", f"MACsec SCI {macsec['sci']}")
            key_ref(macsec["txKeyId"], "macsec", pointer + "/macsec/txKeyId")
            rx_seen: dict[Any, str] = {}
            for i, rx in enumerate(macsec["rxKeys"]):
                if rx["sci"] == macsec["sci"]:
                    errors.add("XCV-E073", f"{pointer}/macsec/rxKeys/{i}/sci", "receive SCI equals the transmit SCI")
                unique(rx_seen, rx["sci"], f"{pointer}/macsec/rxKeys/{i}/sci", f"receive SCI {rx['sci']}")
                key_ref(rx["keyId"], "macsec", f"{pointer}/macsec/rxKeys/{i}/keyId")
        taprio = link.get("taprio")
        if taprio is not None:
            t_pointer = pointer + "/taprio"
            if sum(entry["intervalNs"] for entry in taprio["entries"]) != taprio["cycleNs"]:
                errors.add("XCV-E070", t_pointer + "/cycleNs", "cycleNs must equal the sum of entry intervals")
            if any(tc >= taprio["numTc"] for tc in taprio["map"]):
                errors.add("XCV-E070", t_pointer + "/map", "map names a traffic class >= numTc")
            if len(taprio["queues"]) != taprio["numTc"]:
                errors.add("XCV-E070", t_pointer + "/queues", "queues must declare one count@offset per traffic class")
            expected = 0
            for i, queue in enumerate(taprio["queues"]):
                if queue["offset"] != expected:
                    errors.add("XCV-E070", f"{t_pointer}/queues/{i}", "queue ranges must be contiguous from offset 0")
                expected = queue["offset"] + queue["count"]
            for i, entry in enumerate(taprio["entries"]):
                if entry["gateMask"] >> taprio["numTc"]:
                    errors.add("XCV-E070", f"{t_pointer}/entries/{i}/gateMask", "gateMask opens a gate >= numTc")
        gptp = link.get("gptp")
        if gptp is not None:
            physical = link["interface"]
            unique(gptp_seen, (link["node"], physical), pointer + "/gptp", f"gPTP port {physical!r} on node {link['node']!r}")
            if gptp.get("transport", "l2") == "udpv4" and "multicast" in gptp:
                errors.add("XCV-E074", pointer + "/gptp/multicast", "multicast applies to the l2 transport only")
            if gptp.get("transport", "l2") == "udpv4" and "ipv4" not in link:
                errors.add("XCV-E074", pointer + "/gptp/transport", "udpv4 transport requires an ipv4 address on the link")
        out_links.append({
            "id": link["id"], "link": link["link"], "node": link["node"], "interface": link["interface"],
            "ipv4": link.get("ipv4"),
            "attachment": None if attachment is None else {
                "kind": "veth", "peer": attachment["peer"], "peerNode": attachment["peerNode"],
                "bridge": attachment["bridge"], "txQueues": attachment.get("txQueues", 1),
                "portVlans": sorted(
                    ({"id": v["id"], "pvid": bool(v.get("pvid", False)), "untagged": bool(v.get("untagged", False))}
                     for v in _list(attachment.get("portVlans"))),
                    key=lambda v: v["id"],
                ),
            },
            "vlan": {"id": vlan["id"], "pcp": vlan.get("pcp")} if vlan is not None else None,
            "macsec": None if macsec is None else {
                "name": macsec_name, "sci": macsec["sci"], "txKeyId": macsec["txKeyId"],
                "rxKeys": sorted((dict(rx) for rx in macsec["rxKeys"]), key=lambda rx: rx["sci"]),
            },
            "prp": dict(prp) if prp is not None else None,
            "taprio": None if taprio is None else {
                "numTc": taprio["numTc"], "map": list(taprio["map"]),
                "queues": [dict(queue) for queue in taprio["queues"]],
                "baseTimeNs": taprio["baseTimeNs"], "cycleNs": taprio["cycleNs"],
                "entries": [dict(entry) for entry in taprio["entries"]],
            },
            "gptp": None if gptp is None else {
                "role": gptp["role"], "domain": gptp["domain"], "profile": "gptp",
                "transport": gptp.get("transport", "l2"),
                "multicast": gptp.get("multicast", "ieee-802.1as") if gptp.get("transport", "l2") == "l2" else None,
                "neighborPropDelayThreshNs": gptp.get("neighborPropDelayThreshNs", 800),
            },
        })

    # Bridges -------------------------------------------------------------------------------
    bridges: dict[str, Mapping[str, Any]] = {}
    bridge_seen: dict[Any, str] = {}
    out_bridges: list[dict[str, Any]] = []
    for index, bridge in enumerate(_list(payload.get("ethernet", {}).get("bridges"))):
        pointer = f"{P}/ethernet/bridges/{index}"
        unique(bridge_seen, bridge["id"], pointer + "/id", f"bridge id {bridge['id']!r}")
        node_ref(bridge["node"], pointer + "/node")
        unique(device_seen, (bridge["node"], bridge["name"]), pointer + "/name", f"device {bridge['name']!r} on node {bridge['node']!r}")
        bridges[bridge["id"]] = bridge
        out_bridges.append({
            "id": bridge["id"], "node": bridge["node"], "name": bridge["name"],
            "vlanFiltering": bool(bridge.get("vlanFiltering", False)),
            "forwardPtp": bool(bridge.get("forwardPtp", False)),
            "members": sorted(_list(bridge.get("members"))), "ipv4": bridge.get("ipv4"),
            "ports": [],
        })
        if bridge.get("mode", "bridge") == "redirect" or "adoptMac" in bridge:
            if bridge.get("mode") != "redirect":
                errors.add("XCV-E077", pointer + "/adoptMac", "adoptMac applies to redirect attachments only")
            elif len(_list(bridge.get("members"))) != 1 or bridge.get("vlanFiltering") or bridge.get("forwardPtp") or bridge.get("ipv4"):
                errors.add("XCV-E077", pointer + "/mode", "a redirect attachment has exactly one member and no bridge options")
            # Emitted only for redirect attachments, so existing bridge tables keep their digests.
            out_bridges[-1].update({"mode": "redirect", "adoptMac": bridge.get("adoptMac")})
    by_id = {item["id"]: item for item in out_bridges}
    for index, link, a_pointer in attachments:
        attachment = link["attachment"]
        bridge = bridges.get(attachment["bridge"])
        if bridge is None:
            errors.add("XCV-E075", a_pointer + "/bridge", f"bridge {attachment['bridge']!r} is not declared in ethernet.bridges")
            continue
        if bridge["node"] != attachment["peerNode"]:
            errors.add("XCV-E075", a_pointer + "/bridge", f"bridge {bridge['id']!r} is not on peer node {attachment['peerNode']!r}")
        if attachment.get("portVlans") and not bridge.get("vlanFiltering", False):
            errors.add("XCV-E075", a_pointer + "/portVlans", f"bridge {bridge['id']!r} has no VLAN filtering")
        if attachment["peer"] in _list(bridge.get("members")):
            errors.add("XCV-E075", a_pointer + "/peer", "attachment peers join their bridge implicitly; do not list them as members")
        by_id[bridge["id"]]["ports"].append(attachment["peer"])
    for item in out_bridges:
        item["ports"] = sorted(item["ports"])

    if signal_total > MAX_SIGNALS:
        errors.add("XCV-E080", P, f"total signal count {signal_total} exceeds {MAX_SIGNALS}")

    limitations = sorted({
        *(f"key {key['id']} ({key['purpose']}) is demonstration material; no key management" for key in out_keys),
        *(["taprio is realized in software mode without timing guarantees"] if any(l["taprio"] for l in out_links) else []),
        *(["gPTP uses software timestamping; no hardware time-stamping accuracy"] if any(l["gptp"] for l in out_links) else []),
        *(["gPTP multicast 'forwardable' deviates from IEEE 802.1AS addressing"]
          if any(l["gptp"] and l["gptp"]["multicast"] == "forwardable" for l in out_links) else []),
        *(["MACsec uses static demonstration SAKs without MKA"] if any(l["macsec"] for l in out_links) else []),
    })

    return {
        "schema": BINDING_TABLE_SCHEMA,
        "generator": {"name": GENERATOR, "version": GENERATOR_VERSION},
        "source": {
            "deployment": _uri(graph.deployment), "deploymentRevision": graph.deployment.get("revision"),
            "system": _uri(graph.system), "systemRevision": graph.system.get("revision"),
            "profile": _uri(graph.profile), "profileSchema": PROFILE_SCHEMA_ID,
        },
        "protocolRefs": {key: protocol_refs[key] for key in sorted(protocol_refs)},
        "canBuses": sorted(out_buses, key=lambda b: b["id"]),
        "canFrames": sorted(out_frames, key=lambda f: (f["bus"], f["extended"], f["canId"])),
        "someipServices": sorted(out_services, key=lambda s: (s["serviceId"], s["instanceId"])),
        "sd": dict(sd) if sd is not None else None,
        "nodes": sorted(out_nodes, key=lambda n: n["id"]),
        "ethernet": {"links": sorted(out_links, key=lambda l: l["id"]),
                     "bridges": sorted(out_bridges, key=lambda b: b["id"])},
        "keys": sorted(out_keys, key=lambda k: k["id"]),
        "limitations": limitations,
    }


def _uri(resource: Mapping[str, Any]) -> str:
    identity = resource["identity"]
    uri = identity.get("uri")
    if isinstance(uri, str):
        return uri
    return f"xdl://{identity['namespace']}/{str(identity['kind']).lower()}/{identity['name']}"


# --------------------------------------------------------------------------------------
# C++ emitter
# --------------------------------------------------------------------------------------


def _cxx_string(value: str | None) -> str:
    if value is None:
        return "nullptr"
    out = ['"']
    for byte in value.encode("utf-8"):
        character = chr(byte)
        if character in ('"', "\\"):
            out.append("\\" + character)
        elif 0x20 <= byte < 0x7F and character != "?":
            out.append(character)
        else:
            out.append(f"\\{byte:03o}")
    out.append('"')
    return "".join(out)


def _cxx_double(value: float) -> str:
    text = repr(float(value))
    if "e" not in text and "." not in text:  # pragma: no cover - repr of float always has one
        text += ".0"
    return text


def _cxx_bool(value: Any) -> str:
    return "true" if value else "false"


def _cxx_ipv4(text: str) -> str:
    return "{" + ", ".join(str(octet) for octet in _ipv4_octets(text)) + "}"


def _cxx_array(type_name: str, name: str, items: list[str], comment: str | None = None) -> list[str]:
    lines = [f"// {comment}"] if comment else []
    if not items:
        lines.append(f"inline constexpr std::array<{type_name}, 0> {name}{{}};")
        return lines
    lines.append(f"inline constexpr std::array<{type_name}, {len(items)}> {name}{{{{")
    lines.extend(f"    {item}," for item in items)
    lines.append("}};")
    return lines


_E2E_NONE = "{E2EProfile::kNone, 0, E2EDataIdMode::kNotApplicable, 0, 0, 0, 0, 0, 0, E2EDataScope::kWholePdu}"
_SECOC_NONE = "{false, 0, kNoIndex, 0, 0, 0, 0}"


def _cxx_e2e(e2e: Mapping[str, Any] | None, someip: bool = False) -> str:
    if e2e is None:
        return _E2E_NONE
    length = e2e.get("dataLengthBits") or 0
    scope = "kWholePdu" if not someip else ("kPayload" if e2e.get("dataScope") == "payload" else "kHeaderInclusive")
    if e2e["profile"] == "P05":
        return (f"{{E2EProfile::kP05, {e2e['dataId']}, E2EDataIdMode::kNotApplicable, {e2e['offsetBits']}, "
                f"0, 0, 0, {e2e['maxDeltaCounter']}, {length}, E2EDataScope::{scope}}}")
    mode = "kNibble" if e2e["dataIdMode"] == "nibble" else "kBoth"
    return (f"{{E2EProfile::kP11, {e2e['dataId']}, E2EDataIdMode::{mode}, 0, {e2e['crcOffsetBits']}, "
            f"{e2e['counterOffsetBits']}, {e2e.get('nibbleOffsetBits') or 0}, {e2e['maxDeltaCounter']}, {length}, "
            f"E2EDataScope::{scope}}}")


def _cxx_secoc(secoc: Mapping[str, Any] | None, key_index: Mapping[str, int]) -> str:
    if secoc is None:
        return _SECOC_NONE
    return (f"{{true, {secoc['dataId']}, {key_index[secoc['keyId']]}, {secoc['freshnessValueBits']}, "
            f"{secoc['truncatedFreshnessBits']}, {secoc['truncatedMacBits']}, {secoc['authenticLengthBytes'] or 0}}}")


def _cxx_signal(signal: Mapping[str, Any]) -> str:
    order = "kIntel" if signal["byteOrder"] == "intel" else "kMotorola"
    return (f"{{{_cxx_string(signal['name'])}, {signal['startBit']}, {signal['length']}, ByteOrder::{order}, "
            f"{_cxx_bool(signal['signed'])}, {_cxx_double(signal['factor'])}, {_cxx_double(signal['offset'])}, "
            f"{_cxx_double(signal['min'])}, {_cxx_double(signal['max'])}, {_cxx_string(signal['unit'])}}}")


_HEADER_TYPES = """\
inline constexpr std::uint16_t kNoIndex = 0xFFFFU;

enum class ByteOrder : std::uint8_t { kIntel = 0, kMotorola = 1 };
enum class E2EProfile : std::uint8_t { kNone = 0, kP05 = 5, kP11 = 11 };
enum class E2EDataIdMode : std::uint8_t { kNotApplicable = 0, kBoth = 1, kNibble = 2 };
// Protected data of an E2E binding (RF-008): kWholePdu = the CAN frame's authentic PDU;
// kHeaderInclusive = SOME/IP PRS scope (8 header bytes from Request ID, then the payload; offsets
// and data_length_bits include the 64 header bits); kPayload = SOME/IP payload only (declared
// deviation). The v0.1 SomeIpProvider executes kPayload only; kHeaderInclusive is table-level.
enum class E2EDataScope : std::uint8_t { kWholePdu = 0, kHeaderInclusive = 1, kPayload = 2 };
enum class KeyPurpose : std::uint8_t { kSecoc = 0, kMacsec = 1 };
enum class NodeKind : std::uint8_t { kZephyrEcu = 0, kLinuxEcu = 1, kHpc = 2, kSwitch = 3 };
enum class GptpRole : std::uint8_t { kGrandmaster = 0, kSlave = 1, kAuto = 2 };

struct Signal {
    const char* name;
    std::uint16_t start_bit;  // DBC numbering; LSB for intel, MSB for motorola
    std::uint8_t length;
    ByteOrder byte_order;
    bool is_signed;
    double factor;
    double offset;
    double minimum;
    double maximum;
    const char* unit;
};

struct E2EParams {
    E2EProfile profile;
    std::uint16_t data_id;
    E2EDataIdMode data_id_mode;
    std::uint16_t offset_bits;          // P05
    std::uint16_t crc_offset_bits;      // P11
    std::uint16_t counter_offset_bits;  // P11
    std::uint16_t nibble_offset_bits;   // P11 nibble mode
    std::uint8_t max_delta_counter;
    std::uint32_t data_length_bits;     // 0 = variable length
    E2EDataScope data_scope;            // what the offsets and data_length_bits refer to
};

struct SecOcParams {
    bool enabled;
    std::uint16_t data_id;
    std::uint16_t key_index;  // into kKeys
    std::uint8_t freshness_value_bits;
    std::uint8_t truncated_freshness_bits;
    std::uint8_t truncated_mac_bits;
    std::uint16_t authentic_length_bytes;
};

struct Key {
    const char* id;
    KeyPurpose purpose;
    std::array<std::uint8_t, 16> material;  // demonstration key material only
};

struct CanBus {
    const char* id;
    const char* network;
    const char* interface_name;
    bool fd;
    bool brs;
    const char* dbc_path;
    const char* dbc_sha256;
};

struct CanFrame {
    const char* route;  // nullptr when unbound
    std::uint16_t bus_index;
    const char* name;
    std::uint32_t can_id;
    bool extended;
    bool fd;
    bool brs;
    std::uint8_t length;
    std::uint32_t cycle_ms;  // 0 = not cyclic
    std::uint16_t first_signal;
    std::uint16_t signal_count;
    E2EParams e2e;
    SecOcParams secoc;
};

struct Ipv4Endpoint {
    std::array<std::uint8_t, 4> address;
    std::uint16_t udp_port;
};

struct SomeIpEvent {
    const char* route;
    std::uint16_t service_index;
    const char* name;
    std::uint16_t event_id;
    std::uint16_t payload_length;
    bool opaque;
    std::uint16_t first_signal;
    std::uint16_t signal_count;
    std::uint32_t cycle_ms;
    E2EParams e2e;
    SecOcParams secoc;
};

struct SomeIpMethod {
    const char* route;
    std::uint16_t service_index;
    const char* name;
    std::uint16_t method_id;
    E2EParams e2e;
};

struct SomeIpEventgroup {
    std::uint16_t service_index;
    std::uint16_t eventgroup_id;
    bool has_multicast;
    Ipv4Endpoint multicast;
    std::uint16_t first_event_ref;  // into kEventgroupEventRefs
    std::uint16_t event_ref_count;
};

struct SomeIpService {
    const char* name;
    std::uint16_t service_id;
    std::uint16_t instance_id;
    std::uint8_t major_version;
    std::uint32_t minor_version;
    std::uint16_t provider_node_index;
    Ipv4Endpoint unicast;
    std::uint16_t first_eventgroup;
    std::uint16_t eventgroup_count;
    std::uint16_t first_event;
    std::uint16_t event_count;
    std::uint16_t first_method;
    std::uint16_t method_count;
};

struct SdTiming {
    bool present;
    Ipv4Endpoint multicast;
    std::uint32_t initial_delay_min_ms;
    std::uint32_t initial_delay_max_ms;
    std::uint32_t repetition_base_delay_ms;
    std::uint8_t repetition_max;
    std::uint32_t cyclic_offer_delay_ms;
    std::uint32_t ttl_seconds;
    std::uint32_t request_response_delay_ms;
};

struct Ipv4Cidr {
    std::array<std::uint8_t, 4> address;
    std::uint8_t prefix_length;
};

struct Node {
    const char* id;
    NodeKind kind;
    std::uint16_t first_ipv4;  // into kNodeIpv4
    std::uint16_t ipv4_count;
    std::uint16_t first_vlan;  // into kNodeVlans
    std::uint16_t vlan_count;
};

struct MacsecRxKey {
    std::uint64_t sci;
    std::uint16_t key_index;
};

struct TaprioQueue {
    std::uint8_t count;
    std::uint8_t offset;
};

struct TaprioEntry {
    std::uint8_t gate_mask;
    std::uint32_t interval_ns;
};

struct PortVlan {
    std::uint16_t vlan_id;
    bool pvid;
    bool untagged;
};

struct Bridge {
    const char* id;
    std::uint16_t node_index;
    const char* name;
    bool vlan_filtering;
    bool forward_ptp;
};

struct EthernetLink {
    const char* id;
    const char* xdl_link;
    std::uint16_t node_index;
    const char* interface_name;
    bool has_attachment;          // veth cable to a switch node
    const char* attachment_peer;  // peer interface in the switch node namespace
    std::uint16_t attachment_peer_node_index;
    std::uint16_t attachment_bridge_index;  // into kBridges
    std::uint8_t attachment_tx_queues;
    std::uint16_t first_port_vlan;  // into kPortVlans
    std::uint16_t port_vlan_count;
    bool has_ipv4;
    Ipv4Cidr ipv4;
    bool has_vlan;
    std::uint16_t vlan_id;
    std::int8_t vlan_pcp;  // -1 = not set
    bool has_macsec;
    const char* macsec_name;
    std::uint64_t macsec_sci;
    std::uint16_t macsec_tx_key_index;
    std::uint16_t first_macsec_rx;  // into kMacsecRxKeys
    std::uint16_t macsec_rx_count;
    bool has_prp;
    const char* prp_slave_a;
    const char* prp_slave_b;
    bool has_taprio;
    std::uint8_t taprio_num_tc;
    std::array<std::uint8_t, 16> taprio_map;
    std::uint16_t first_taprio_queue;  // into kTaprioQueues
    std::uint16_t taprio_queue_count;
    std::uint64_t taprio_base_time_ns;
    std::uint32_t taprio_cycle_ns;
    std::uint16_t first_taprio_entry;  // into kTaprioEntries
    std::uint16_t taprio_entry_count;
    bool has_gptp;
    GptpRole gptp_role;
    std::uint8_t gptp_domain;
};
"""


def emit_header(table: Mapping[str, Any], name: str) -> str:
    """Render the self-contained generated C++ header for a canonical binding table."""

    if not _CXX_NAME.match(name):
        raise ValueError("name must match [a-z_][a-z0-9_]{0,62}")
    key_index = {key["id"]: index for index, key in enumerate(table["keys"])}
    node_index = {node["id"]: index for index, node in enumerate(table["nodes"])}
    bus_index = {bus["id"]: index for index, bus in enumerate(table["canBuses"])}
    signals: list[str] = []

    def add_signals(items: list[Mapping[str, Any]]) -> tuple[int, int]:
        first = len(signals)
        signals.extend(_cxx_signal(signal) for signal in items)
        return (first if items else 0xFFFF), len(items)

    keys = [
        f"{{{_cxx_string(key['id'])}, KeyPurpose::k{'Secoc' if key['purpose'] == 'secoc' else 'Macsec'}, "
        f"{{{', '.join('0x' + key['material']['hex'][i:i + 2] for i in range(0, 32, 2))}}}}}"
        for key in table["keys"]
    ]
    buses = [
        f"{{{_cxx_string(bus['id'])}, {_cxx_string(bus['network'])}, {_cxx_string(bus['interface'])}, "
        f"{_cxx_bool(bus['fd'])}, {_cxx_bool(bus['brs'])}, {_cxx_string(bus['dbc']['path'])}, "
        f"{_cxx_string(bus['dbc']['sha256'])}}}"
        for bus in table["canBuses"]
    ]
    frames: list[str] = []
    for frame in table["canFrames"]:
        first, count = add_signals(frame["signals"])
        frames.append(
            f"{{{_cxx_string(frame['route'])}, {bus_index[frame['bus']]}, {_cxx_string(frame['name'])}, "
            f"0x{frame['canId']:X}U, {_cxx_bool(frame['extended'])}, {_cxx_bool(frame['fd'])}, "
            f"{_cxx_bool(frame['brs'])}, {frame['length']}, {frame['cycleMs'] or 0}, {first}, {count}, "
            f"{_cxx_e2e(frame['e2e'])}, {_cxx_secoc(frame['secoc'], key_index)}}}"
        )
    services: list[str] = []
    events: list[str] = []
    methods: list[str] = []
    groups: list[str] = []
    group_refs: list[str] = []
    for s_index, service in enumerate(table["someipServices"]):
        first_event = len(events)
        event_index: dict[str, int] = {}
        for event in service["events"]:
            event_index[event["name"]] = len(events)
            first, count = add_signals(event["payload"]["signals"])
            events.append(
                f"{{{_cxx_string(event['route'])}, {s_index}, {_cxx_string(event['name'])}, 0x{event['eventId']:04X}U, "
                f"{event['payload']['lengthBytes']}, {_cxx_bool(event['payload']['opaque'])}, {first}, {count}, "
                f"{event['cycleMs'] or 0}, {_cxx_e2e(event['e2e'], someip=True)}, {_cxx_secoc(event['secoc'], key_index)}}}"
            )
        first_method = len(methods)
        for method in service["methods"]:
            methods.append(
                f"{{{_cxx_string(method['route'])}, {s_index}, {_cxx_string(method['name'])}, "
                f"0x{method['methodId']:04X}U, {_cxx_e2e(method['e2e'], someip=True)}}}"
            )
        first_group = len(groups)
        for group in service["eventgroups"]:
            first_ref = len(group_refs)
            group_refs.extend(str(event_index[event]) for event in group["events"])
            multicast = group["multicast"]
            endpoint = (f"{{{_cxx_ipv4(multicast['ipv4'])}, {multicast['udpPort']}}}" if multicast else "{{0, 0, 0, 0}, 0}")
            groups.append(
                f"{{{s_index}, 0x{group['id']:04X}U, {_cxx_bool(multicast)}, {endpoint}, {first_ref}, {len(group['events'])}}}"
            )
        unicast = service["unicast"]
        services.append(
            f"{{{_cxx_string(service['name'])}, 0x{service['serviceId']:04X}U, 0x{service['instanceId']:04X}U, "
            f"{service['majorVersion']}, {service['minorVersion']}U, {node_index[service['provider']]}, "
            f"{{{_cxx_ipv4(unicast['ipv4'])}, {unicast['udpPort']}}}, {first_group}, {len(service['eventgroups'])}, "
            f"{first_event}, {len(service['events'])}, {first_method}, {len(service['methods'])}}}"
        )
    sd = table["sd"]
    if sd is None:
        sd_text = "{false, {{0, 0, 0, 0}, 0}, 0, 0, 0, 0, 0, 0, 0}"
    else:
        sd_text = (
            f"{{true, {{{_cxx_ipv4(sd['multicastIpv4'])}, {sd['port']}}}, {sd['initialDelayMinMs']}, "
            f"{sd['initialDelayMaxMs']}, {sd['repetitionBaseDelayMs']}, {sd['repetitionMax']}, "
            f"{sd['cyclicOfferDelayMs']}, {sd['ttlSeconds']}, {sd['requestResponseDelayMs']}}}"
        )
    node_ipv4: list[str] = []
    node_vlans: list[str] = []
    nodes: list[str] = []
    kinds = {"zephyr-ecu": "kZephyrEcu", "linux-ecu": "kLinuxEcu", "hpc": "kHpc", "switch": "kSwitch"}
    for node in table["nodes"]:
        first_ip = len(node_ipv4)
        for cidr in node["ipv4"]:
            address, prefix = cidr.split("/")
            node_ipv4.append(f"{{{_cxx_ipv4(address)}, {prefix}}}")
        first_vlan = len(node_vlans)
        node_vlans.extend(str(vlan) for vlan in node["vlans"])
        nodes.append(
            f"{{{_cxx_string(node['id'])}, NodeKind::{kinds[node['kind']]}, {first_ip}, {len(node['ipv4'])}, "
            f"{first_vlan}, {len(node['vlans'])}}}"
        )
    bridge_index = {bridge["id"]: index for index, bridge in enumerate(table["ethernet"]["bridges"])}
    bridges = [
        f"{{{_cxx_string(bridge['id'])}, {node_index[bridge['node']]}, {_cxx_string(bridge['name'])}, "
        f"{_cxx_bool(bridge['vlanFiltering'])}, {_cxx_bool(bridge['forwardPtp'])}}}"
        for bridge in table["ethernet"]["bridges"]
    ]
    port_vlans: list[str] = []
    rx_keys: list[str] = []
    queues: list[str] = []
    entries: list[str] = []
    links: list[str] = []
    roles = {"grandmaster": "kGrandmaster", "slave": "kSlave", "auto": "kAuto"}
    for link in table["ethernet"]["links"]:
        if link["ipv4"]:
            address, prefix = link["ipv4"].split("/")
            ipv4 = f"true, {{{_cxx_ipv4(address)}, {prefix}}}"
        else:
            ipv4 = "false, {{0, 0, 0, 0}, 0}"
        attachment = link["attachment"]
        if attachment:
            first_pv = len(port_vlans)
            port_vlans.extend(f"{{{v['id']}, {_cxx_bool(v['pvid'])}, {_cxx_bool(v['untagged'])}}}" for v in attachment["portVlans"])
            attachment_text = (f"true, {_cxx_string(attachment['peer'])}, {node_index[attachment['peerNode']]}, "
                               f"{bridge_index[attachment['bridge']]}, {attachment['txQueues']}, {first_pv}, "
                               f"{len(attachment['portVlans'])}")
        else:
            attachment_text = "false, nullptr, kNoIndex, kNoIndex, 0, kNoIndex, 0"
        vlan = link["vlan"]
        vlan_text = (f"true, {vlan['id']}, {vlan['pcp'] if vlan['pcp'] is not None else -1}" if vlan else "false, 0, -1")
        macsec = link["macsec"]
        if macsec:
            first_rx = len(rx_keys)
            rx_keys.extend(f"{{0x{rx['sci']}ULL, {key_index[rx['keyId']]}}}" for rx in macsec["rxKeys"])
            macsec_text = (f"true, {_cxx_string(macsec['name'])}, 0x{macsec['sci']}ULL, {key_index[macsec['txKeyId']]}, "
                           f"{first_rx}, {len(macsec['rxKeys'])}")
        else:
            macsec_text = "false, nullptr, 0ULL, kNoIndex, kNoIndex, 0"
        prp = link["prp"]
        prp_text = (f"true, {_cxx_string(prp['slaveA'])}, {_cxx_string(prp['slaveB'])}" if prp else "false, nullptr, nullptr")
        taprio = link["taprio"]
        if taprio:
            first_queue = len(queues)
            queues.extend(f"{{{queue['count']}, {queue['offset']}}}" for queue in taprio["queues"])
            first_entry = len(entries)
            entries.extend(f"{{0x{entry['gateMask']:02X}U, {entry['intervalNs']}U}}" for entry in taprio["entries"])
            taprio_text = (f"true, {taprio['numTc']}, {{{', '.join(str(tc) for tc in taprio['map'])}}}, {first_queue}, "
                           f"{len(taprio['queues'])}, {taprio['baseTimeNs']}ULL, {taprio['cycleNs']}U, {first_entry}, "
                           f"{len(taprio['entries'])}")
        else:
            taprio_text = "false, 0, {}, kNoIndex, 0, 0ULL, 0U, kNoIndex, 0"
        gptp = link["gptp"]
        gptp_text = (f"true, GptpRole::{roles[gptp['role']]}, {gptp['domain']}" if gptp else "false, GptpRole::kAuto, 0")
        links.append(
            f"{{{_cxx_string(link['id'])}, {_cxx_string(link['link'])}, {node_index[link['node']]}, "
            f"{_cxx_string(link['interface'])}, {attachment_text}, {ipv4}, {vlan_text}, {macsec_text}, {prp_text}, {taprio_text}, {gptp_text}}}"
        )

    namespace = f"xverse::xcom_vehicle::generated::{name}"
    lines = [
        "// Generated by xverse_xdl.xcom_vehicle_plan " + GENERATOR_VERSION + ". Do not edit.",
        "// Source: " + table["source"]["deployment"] + " (" + str(table["source"]["deploymentRevision"]) + ")",
        "// Binding table " + table["digest"],
        "// Equivalent to binding-table.json; key material is demonstration-only.",
        "#pragma once",
        "",
        "#include <array>",
        "#include <cstdint>",
        "",
        f"namespace {namespace} {{",
        "",
        f"inline constexpr const char* kBindingTableSchema = {_cxx_string(table['schema'])};",
        f"inline constexpr const char* kBindingTableDigest = {_cxx_string(table['digest'])};",
        "",
        _HEADER_TYPES,
    ]
    lines += _cxx_array("Key", "kKeys", keys) + [""]
    lines += _cxx_array("Signal", "kSignals", signals) + [""]
    lines += _cxx_array("CanBus", "kCanBuses", buses) + [""]
    lines += _cxx_array("CanFrame", "kCanFrames", frames) + [""]
    lines += _cxx_array("Node", "kNodes", nodes) + [""]
    lines += _cxx_array("Ipv4Cidr", "kNodeIpv4", node_ipv4) + [""]
    lines += _cxx_array("std::uint16_t", "kNodeVlans", node_vlans) + [""]
    lines += _cxx_array("SomeIpService", "kSomeIpServices", services) + [""]
    lines += _cxx_array("SomeIpEvent", "kSomeIpEvents", events) + [""]
    lines += _cxx_array("SomeIpMethod", "kSomeIpMethods", methods) + [""]
    lines += _cxx_array("SomeIpEventgroup", "kSomeIpEventgroups", groups) + [""]
    lines += _cxx_array("std::uint16_t", "kEventgroupEventRefs", group_refs) + [""]
    lines += [f"inline constexpr SdTiming kSd{sd_text};", ""]
    lines += _cxx_array("MacsecRxKey", "kMacsecRxKeys", rx_keys) + [""]
    lines += _cxx_array("TaprioQueue", "kTaprioQueues", queues) + [""]
    lines += _cxx_array("TaprioEntry", "kTaprioEntries", entries) + [""]
    lines += _cxx_array("Bridge", "kBridges", bridges) + [""]
    lines += _cxx_array("PortVlan", "kPortVlans", port_vlans) + [""]
    lines += _cxx_array("EthernetLink", "kEthernetLinks", links) + [""]
    lines += [f"}}  // namespace {namespace}", ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------------------
# File entry point and CLI
# --------------------------------------------------------------------------------------


def compile_files(
    resources: Sequence[str | Path],
    *,
    name: str,
    profile_schema_path: str | Path | None = None,
    dbc_root: str | Path | None = None,
) -> CompileResult:
    """Validate XDL files with the repository validator, then compile the vehicle payload.

    XDL diagnostics are reported as ``XCV-E001`` (input) or ``XCV-E003`` (extension schema)
    errors carrying the XDL code in the message.
    """

    from .normalize import canonical_json  # repository validator (declares jsonschema)
    from .validate import validate_files

    schema_path = Path(profile_schema_path) if profile_schema_path is not None else _default_profile_schema_path()
    result = validate_files(tuple(Path(item) for item in resources), profile_schema_paths=(schema_path,))
    if not result.is_valid or not result.resources:
        errors = []
        for item in result.diagnostics:
            code = "XCV-E003" if item.code == "XDL-SEMANTIC-EXTENSION-SCHEMA" else "XCV-E001"
            source = item.location.source if item.location else "<input>"
            errors.append(XcvError(code, item.pointer or "", f"{item.code} {source}: {item.message}"))
        raise XcvRejected(errors or [XcvError("XCV-E001", "", "XDL validation produced no resources")])
    graph = json.loads(canonical_json(result.resources, include_source_map=True))
    return compile_binding_table(graph, name=name, dbc_root=dbc_root,
                                 profile_schema=load_profile_schema(schema_path))


def write_outputs(result: CompileResult, out_dir: str | Path) -> tuple[Path, Path]:
    """Write ``binding-table.json`` and ``<name>_bindings.hpp`` into *out_dir*."""

    directory = Path(out_dir)
    directory.mkdir(parents=True, exist_ok=True)
    table_path = directory / "binding-table.json"
    header_path = directory / f"{result.name}_bindings.hpp"
    table_path.write_bytes(result.table_bytes)
    header_path.write_bytes(result.header.encode("utf-8"))
    return table_path, header_path


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m xverse_xdl.xcom_vehicle_plan",
        description="Compile XDL Profile io.xverse.xcom.vehicle v0.1 into a binding table and C++ tables.",
    )
    parser.add_argument("--profile-schema", "--profile", dest="profile_schema", metavar="PATH",
                        help="vehicle Profile schema (default: bundled xcom-vehicle-v0.1.schema.json)")
    parser.add_argument("--graph", metavar="NORMALIZED.json",
                        help="compile an already normalized graph (xdl normalize output) instead of RESOURCE files")
    parser.add_argument("--dbc-root", metavar="DIR",
                        help="directory for relative DBC paths (default: directory of the Deployment source)")
    parser.add_argument("--out-dir", required=True, metavar="DIR")
    parser.add_argument("--name", required=True, metavar="NAME", help="C++ namespace leaf and header stem")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("resources", nargs="*", metavar="RESOURCE")
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    """CLI: 0 compiled, 1 rejected (XCV errors), 2 invocation or internal failure."""

    args = _parser().parse_args(arguments)
    if bool(args.graph) == bool(args.resources):
        print("xcom-vehicle: give either --graph or RESOURCE files", file=sys.stderr)
        return 2
    try:
        if args.graph:
            graph = json.loads(Path(args.graph).read_text(encoding="utf-8"))
            dbc_root = args.dbc_root if args.dbc_root else Path(args.graph).parent
            result = compile_binding_table(graph, name=args.name, dbc_root=dbc_root,
                                           profile_schema=load_profile_schema(args.profile_schema))
        else:
            result = compile_files(args.resources, name=args.name, profile_schema_path=args.profile_schema,
                                   dbc_root=args.dbc_root)
        table_path, header_path = write_outputs(result, args.out_dir)
    except XcvRejected as rejected:
        if args.format == "json":
            sys.stdout.write(json.dumps({"compiled": False, "errors": [e.to_data() for e in rejected.errors]},
                                        sort_keys=True, separators=(",", ":")) + "\n")
        else:
            for error in rejected.errors:
                print(f"ERROR {error}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as error:
        print(f"xcom-vehicle: {error}", file=sys.stderr)
        return 2
    if args.format == "json":
        sys.stdout.write(json.dumps({"compiled": True, "digest": result.digest, "table": str(table_path),
                                     "header": str(header_path)}, sort_keys=True, separators=(",", ":")) + "\n")
    else:
        print(f"binding table {result.digest}")
        print(f"  {table_path}")
        print(f"  {header_path}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
