"""Instruction set architecture definitions for UVM Variant 20."""

from dataclasses import dataclass

from src.errors import AssemblerError


COMMAND_SIZE_BYTES = 5
REGISTER_COUNT = 16
DATA_MEMORY_SIZE = 2048

OPCODE_DIV = 1
OPCODE_LOAD_CONST = 2
OPCODE_WRITE_MEM = 5
OPCODE_READ_MEM = 7

OP_LOAD_CONST = "load_const"
OP_READ_MEM = "read_mem"
OP_WRITE_MEM = "write_mem"
OP_DIV = "div"

OPCODE_MASK = 0x7
FIELD_B_SHIFT = 3
FIELD_B_MASK = 0xF
FIELD_C_SHIFT = 7
REG_FIELD_MASK = 0xF
MEM_ADDR_MASK = 0x7FF
CONST_MASK = 0xFFFFFFFF
CONST_SIGN_BIT = 0x80000000
CONST_MODULO = 0x100000000

MIN_REG_ADDR = 0
MAX_REG_ADDR = 15
MIN_MEM_ADDR = 0
MAX_MEM_ADDR = 2047
MIN_CONST_VAL = -2147483648
MAX_CONST_VAL = 2147483647


@dataclass(frozen=True)
class Instruction:
    """Intermediate representation of a single UVM Variant 20 command."""

    name: str
    opcode: int
    field_b: int
    field_c: int


def validate_int_range(
    value: object, min_val: int, max_val: int, label: str
) -> int:
    """Validate that value is an int in [min_val, max_val] (not bool)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise AssemblerError(f"{label} must be an integer, got {value!r}")
    if value < min_val or value > max_val:
        raise AssemblerError(
            f"{label} out of range [{min_val}, {max_val}]: {value}"
        )
    return value


def format_ir_line(instruction: Instruction) -> str:
    """Format a single instruction into spec test field notation."""
    return (
        f"A={instruction.opcode}, "
        f"B={instruction.field_b}, "
        f"C={instruction.field_c}"
    )


def format_ir_program(instructions: list[Instruction]) -> str:
    """Format a sequence of intermediate instructions line by line."""
    return "\n".join(format_ir_line(item) for item in instructions)
