"""JSON assembly language parser for UVM Variant 20."""

from dataclasses import dataclass
import json
from typing import Any

from src.errors import AssemblerError
from src.isa import (
    Instruction,
    MAX_CONST_VAL,
    MAX_MEM_ADDR,
    MAX_REG_ADDR,
    MIN_CONST_VAL,
    MIN_MEM_ADDR,
    MIN_REG_ADDR,
    OPCODE_DIV,
    OPCODE_LOAD_CONST,
    OPCODE_READ_MEM,
    OPCODE_WRITE_MEM,
    OP_DIV,
    OP_LOAD_CONST,
    OP_READ_MEM,
    OP_WRITE_MEM,
    validate_int_range,
)


ALLOWED_ROOT_KEYS = frozenset({"program", "description"})
OP_KEY = "op"
PROGRAM_KEY = "program"
DESCRIPTION_KEY = "description"


@dataclass(frozen=True)
class CommandSpec:
    """Declarative field specification for a JSON assembly command."""

    opcode: int
    field_b_key: str
    field_b_bounds: tuple[int, int]
    field_c_key: str
    field_c_bounds: tuple[int, int]


COMMAND_SPECS: dict[str, CommandSpec] = {
    OP_LOAD_CONST: CommandSpec(
        OPCODE_LOAD_CONST,
        "reg",
        (MIN_REG_ADDR, MAX_REG_ADDR),
        "const",
        (MIN_CONST_VAL, MAX_CONST_VAL),
    ),
    OP_READ_MEM: CommandSpec(
        OPCODE_READ_MEM,
        "addr_reg",
        (MIN_REG_ADDR, MAX_REG_ADDR),
        "dest_reg",
        (MIN_REG_ADDR, MAX_REG_ADDR),
    ),
    OP_WRITE_MEM: CommandSpec(
        OPCODE_WRITE_MEM,
        "src_reg",
        (MIN_REG_ADDR, MAX_REG_ADDR),
        "addr",
        (MIN_MEM_ADDR, MAX_MEM_ADDR),
    ),
    OP_DIV: CommandSpec(
        OPCODE_DIV,
        "divisor_reg",
        (MIN_REG_ADDR, MAX_REG_ADDR),
        "target_reg",
        (MIN_REG_ADDR, MAX_REG_ADDR),
    ),
}


def _extract_raw_commands(data: Any) -> list[Any]:
    """Extract the raw command list from a parsed JSON document."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        unknown_keys = set(data.keys()) - ALLOWED_ROOT_KEYS
        if unknown_keys:
            raise AssemblerError(f"Unknown top-level keys: {unknown_keys}")
        if DESCRIPTION_KEY in data and not isinstance(
            data[DESCRIPTION_KEY], str
        ):
            raise AssemblerError("Top-level 'description' must be a string")
        commands = data.get(PROGRAM_KEY)
        if not isinstance(commands, list):
            raise AssemblerError("Top-level 'program' must be a JSON list")
        return commands
    raise AssemblerError("Program JSON must be a list or an object")


def parse_instruction(entry: Any, index: int) -> Instruction:
    """Validate and translate a single JSON command object into IR."""
    if not isinstance(entry, dict):
        raise AssemblerError(f"Command #{index} must be a JSON object")
    op_name = entry.get(OP_KEY)
    if not isinstance(op_name, str) or op_name not in COMMAND_SPECS:
        raise AssemblerError(f"Command #{index} has unknown op: {op_name!r}")
    spec = COMMAND_SPECS[op_name]
    expected_keys = {OP_KEY, spec.field_b_key, spec.field_c_key}
    actual_keys = set(entry.keys())
    if actual_keys != expected_keys:
        raise AssemblerError(
            f"Command #{index} ({op_name}) keys mismatch: "
            f"expected {sorted(expected_keys)}, got {sorted(actual_keys)}"
        )
    min_b, max_b = spec.field_b_bounds
    min_c, max_c = spec.field_c_bounds
    field_b = validate_int_range(
        entry[spec.field_b_key], min_b, max_b, f"Command #{index} field B"
    )
    field_c = validate_int_range(
        entry[spec.field_c_key], min_c, max_c, f"Command #{index} field C"
    )
    return Instruction(op_name, spec.opcode, field_b, field_c)


def parse_json_source(source_text: str) -> list[Instruction]:
    """Parse JSON assembly source text into intermediate representation."""
    try:
        data = json.loads(source_text)
    except json.JSONDecodeError as err:
        raise AssemblerError(f"Invalid JSON syntax: {err}") from err
    raw_commands = _extract_raw_commands(data)
    return [
        parse_instruction(entry, index)
        for index, entry in enumerate(raw_commands)
    ]


def parse_json_file(path: str) -> list[Instruction]:
    """Read and parse a JSON assembly source file into IR."""
    try:
        with open(path, "r", encoding="utf-8") as file_handle:
            source_text = file_handle.read()
    except OSError as err:
        raise AssemblerError(f"Failed to read '{path}': {err}") from err
    return parse_json_source(source_text)
