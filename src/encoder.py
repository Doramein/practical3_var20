"""Machine code encoder and binary decoder for UVM Variant 20."""

from src.errors import AssemblerError, DecodeError
from src.isa import (
    COMMAND_SIZE_BYTES,
    CONST_MASK,
    CONST_MODULO,
    CONST_SIGN_BIT,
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
    OP_DIV,
    OP_LOAD_CONST,
    OP_READ_MEM,
    OP_WRITE_MEM,
    REG_FIELD_MASK,
    validate_int_range,
)


ZERO_OFFSET = 0
ZERO_REMAINDER = 0

FIELD_C_RULES: dict[int, tuple[int, int, int]] = {
    OPCODE_LOAD_CONST: (MIN_CONST_VAL, MAX_CONST_VAL, CONST_MASK),
    OPCODE_READ_MEM: (MIN_REG_ADDR, MAX_REG_ADDR, REG_FIELD_MASK),
    OPCODE_WRITE_MEM: (MIN_MEM_ADDR, MAX_MEM_ADDR, MEM_ADDR_MASK),
    OPCODE_DIV: (MIN_REG_ADDR, MAX_REG_ADDR, REG_FIELD_MASK),
}

DECODE_RULES: dict[int, tuple[str, int, bool]] = {
    OPCODE_LOAD_CONST: (OP_LOAD_CONST, CONST_MASK, True),
    OPCODE_READ_MEM: (OP_READ_MEM, REG_FIELD_MASK, False),
    OPCODE_WRITE_MEM: (OP_WRITE_MEM, MEM_ADDR_MASK, False),
    OPCODE_DIV: (OP_DIV, REG_FIELD_MASK, False),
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


def decode_instruction(chunk: bytes) -> Instruction:
    """Decode a 5-byte little-endian instruction into intermediate form."""
    if len(chunk) != COMMAND_SIZE_BYTES:
        raise DecodeError(
            f"Expected {COMMAND_SIZE_BYTES} bytes, got {len(chunk)}"
        )
    word = int.from_bytes(chunk, byteorder="little")
    opcode = word & OPCODE_MASK
    if opcode not in DECODE_RULES:
        raise DecodeError(f"Unknown opcode in machine code: {opcode}")
    op_name, mask_c, is_signed = DECODE_RULES[opcode]
    field_b = (word >> FIELD_B_SHIFT) & FIELD_B_MASK
    field_c = (word >> FIELD_C_SHIFT) & mask_c
    if is_signed and (field_c & CONST_SIGN_BIT):
        field_c -= CONST_MODULO
    return Instruction(op_name, opcode, field_b, field_c)


def split_code_memory(binary_data: bytes) -> list[bytes]:
    """Split a binary program stream into fixed-size 5-byte instructions."""
    if len(binary_data) % COMMAND_SIZE_BYTES != ZERO_REMAINDER:
        raise DecodeError(
            f"Binary size {len(binary_data)} is not a multiple of "
            f"{COMMAND_SIZE_BYTES} bytes"
        )
    return [
        binary_data[offset : offset + COMMAND_SIZE_BYTES]
        for offset in range(
            ZERO_OFFSET, len(binary_data), COMMAND_SIZE_BYTES
        )
    ]


def format_command_bytes(chunk: bytes) -> str:
    """Format a 5-byte command chunk in UVM specification hex style."""
    return ", ".join(f"0x{byte_val:02X}" for byte_val in chunk)


def format_machine_code(binary_data: bytes) -> str:
    """Format assembled machine code one 5-byte instruction per line."""
    lines = [
        format_command_bytes(chunk) for chunk in split_code_memory(binary_data)
    ]
    return "\n".join(lines)
