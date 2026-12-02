"""Machine code encoder for UVM Variant 20."""

from src.errors import AssemblerError
from src.isa import (
    COMMAND_SIZE_BYTES,
    CONST_MASK,
    FIELD_B_MASK,
    FIELD_B_SHIFT,
    FIELD_C_SHIFT,
    Instruction,
    MAX_CONST_VAL,
    MAX_MEM_ADDR,
    MAX_REG_ADDR,
    MEM_ADDR_MASK,
    MIN_CONST_VAL,
    MIN_MEM_ADDR,
    MIN_REG_ADDR,
    OPCODE_DIV,
    OPCODE_LOAD_CONST,
    OPCODE_MASK,
    OPCODE_READ_MEM,
    OPCODE_WRITE_MEM,
    REG_FIELD_MASK,
    validate_int_range,
)


FIELD_C_RULES: dict[int, tuple[int, int, int]] = {
    OPCODE_LOAD_CONST: (MIN_CONST_VAL, MAX_CONST_VAL, CONST_MASK),
    OPCODE_READ_MEM: (MIN_REG_ADDR, MAX_REG_ADDR, REG_FIELD_MASK),
    OPCODE_WRITE_MEM: (MIN_MEM_ADDR, MAX_MEM_ADDR, MEM_ADDR_MASK),
    OPCODE_DIV: (MIN_REG_ADDR, MAX_REG_ADDR, REG_FIELD_MASK),
}


def encode_instruction(instruction: Instruction) -> bytes:
    """Encode a single intermediate instruction into 5 little-endian bytes."""
    if instruction.opcode not in FIELD_C_RULES:
        raise AssemblerError(f"Unsupported opcode: {instruction.opcode}")
    min_c, max_c, mask_c = FIELD_C_RULES[instruction.opcode]
    field_b = validate_int_range(
        instruction.field_b, MIN_REG_ADDR, MAX_REG_ADDR, "Field B"
    )
    field_c = validate_int_range(instruction.field_c, min_c, max_c, "Field C")
    word = (
        (instruction.opcode & OPCODE_MASK)
        | ((field_b & FIELD_B_MASK) << FIELD_B_SHIFT)
        | ((field_c & mask_c) << FIELD_C_SHIFT)
    )
    return word.to_bytes(COMMAND_SIZE_BYTES, byteorder="little")


def encode_program(instructions: list[Instruction]) -> bytes:
    """Encode a sequence of intermediate instructions into machine code."""
    return b"".join(encode_instruction(item) for item in instructions)


def format_command_bytes(chunk: bytes) -> str:
    """Format a 5-byte command chunk in UVM specification hex style."""
    return ", ".join(f"0x{byte_val:02X}" for byte_val in chunk)


def format_machine_code(binary_data: bytes) -> str:
    """Format assembled machine code one 5-byte instruction per line."""
    lines = [
        format_command_bytes(binary_data[offset : offset + COMMAND_SIZE_BYTES])
        for offset in range(
            MIN_REG_ADDR, len(binary_data), COMMAND_SIZE_BYTES
        )
    ]
    return "\n".join(lines)
