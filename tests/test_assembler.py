"""Unit and CLI tests for the UVM Variant 20 assembler (Stages 1 and 2)."""

from contextlib import redirect_stderr, redirect_stdout
import io
import os
import tempfile
import unittest

from src.assembler import main as assembler_main
from src.encoder import encode_instruction, encode_program
from src.errors import AssemblerError
from src.isa import (
    Instruction,
    OPCODE_DIV,
    OPCODE_LOAD_CONST,
    OPCODE_READ_MEM,
    OPCODE_WRITE_MEM,
    OP_DIV,
    OP_LOAD_CONST,
    OP_READ_MEM,
    OP_WRITE_MEM,
)
from src.parser import parse_json_file, parse_json_source


EXIT_SUCCESS = 0
EXIT_FAILURE = 1
SPEC_TESTS_PATH = os.path.join("examples", "spec_tests.json")
EXPECTED_SPEC_IR = [
    Instruction(OP_LOAD_CONST, OPCODE_LOAD_CONST, 0, 276),
    Instruction(OP_READ_MEM, OPCODE_READ_MEM, 6, 10),
    Instruction(OP_WRITE_MEM, OPCODE_WRITE_MEM, 1, 462),
    Instruction(OP_DIV, OPCODE_DIV, 5, 15),
]
EXPECTED_SPEC_BYTES = bytes(
    [
        0x02, 0x8A, 0x00, 0x00, 0x00,
        0x37, 0x05, 0x00, 0x00, 0x00,
        0x0D, 0xE7, 0x00, 0x00, 0x00,
        0xA9, 0x07, 0x00, 0x00, 0x00,
    ]
)
EXPECTED_TEST_MODE_OUTPUT = (
    "Binary size: 20 bytes\n"
    "0x02, 0x8A, 0x00, 0x00, 0x00\n"
    "0x37, 0x05, 0x00, 0x00, 0x00\n"
    "0x0D, 0xE7, 0x00, 0x00, 0x00\n"
    "0xA9, 0x07, 0x00, 0x00, 0x00\n"
)


class TestAssembler(unittest.TestCase):
    """Tests JSON assembly parsing, binary encoding, and assembler CLI."""

    def test_parse_spec_tests_file(self) -> None:
        """Verify all four Variant 20 specification tests parse to exact IR."""
        instructions = parse_json_file(SPEC_TESTS_PATH)
        self.assertEqual(instructions, EXPECTED_SPEC_IR)

    def test_encode_spec_commands_individually(self) -> None:
        """Verify each Variant 20 specification command matches exact bytes."""
        expected_chunks = [
            bytes([0x02, 0x8A, 0x00, 0x00, 0x00]),
            bytes([0x37, 0x05, 0x00, 0x00, 0x00]),
            bytes([0x0D, 0xE7, 0x00, 0x00, 0x00]),
            bytes([0xA9, 0x07, 0x00, 0x00, 0x00]),
        ]
        for instr, expected in zip(EXPECTED_SPEC_IR, expected_chunks):
            self.assertEqual(encode_instruction(instr), expected)

    def test_encode_full_spec_program(self) -> None:
        """Verify full encoded binary matches specification byte stream."""
        instructions = parse_json_file(SPEC_TESTS_PATH)
        self.assertEqual(encode_program(instructions), EXPECTED_SPEC_BYTES)

    def test_encode_negative_constant_twos_complement(self) -> None:
        """Verify negative 32-bit constants encode in two's complement."""
        instr = Instruction(OP_LOAD_CONST, OPCODE_LOAD_CONST, 0, -1)
        expected = bytes([0x82, 0xFF, 0xFF, 0xFF, 0x7F])
        self.assertEqual(encode_instruction(instr), expected)

    def test_parse_plain_json_array(self) -> None:
        """Verify top-level JSON array syntax is accepted."""
        source = '[{"op": "load_const", "reg": 3, "const": -42}]'
        instructions = parse_json_source(source)
        self.assertEqual(
            instructions,
            [Instruction(OP_LOAD_CONST, OPCODE_LOAD_CONST, 3, -42)],
        )

    def test_reject_unknown_opcode_and_invalid_ir(self) -> None:
        """Verify unknown operation names and bad IR opcodes raise errors."""
        source = '[{"op": "noop", "reg": 0, "const": 1}]'
        with self.assertRaises(AssemblerError):
            parse_json_source(source)
        with self.assertRaises(AssemblerError):
            encode_instruction(Instruction("bad", 3, 0, 0))

    def test_reject_out_of_range_operands(self) -> None:
        """Verify out-of-range register and memory addresses fail."""
        bad_reg = '[{"op": "load_const", "reg": 16, "const": 1}]'
        bad_mem = '[{"op": "write_mem", "src_reg": 0, "addr": 2048}]'
        bad_bool = '[{"op": "div", "divisor_reg": true, "target_reg": 1}]'
        for snippet in (bad_reg, bad_mem, bad_bool):
            with self.assertRaises(AssemblerError):
                parse_json_source(snippet)

    def test_reject_invalid_json_and_keys(self) -> None:
        """Verify malformed JSON and unexpected keys raise AssemblerError."""
        bad_json = '{"program": ['
        bad_keys = '[{"op": "div", "divisor_reg": 1}]'
        bad_root = '{"unknown": []}'
        for snippet in (bad_json, bad_keys, bad_root):
            with self.assertRaises(AssemblerError):
                parse_json_source(snippet)

    def test_cli_stage2_writes_binary_and_prints_bytes(self) -> None:
        """Verify Stage 2 CLI writes binary, prints size, and hex bytes."""
        with tempfile.TemporaryDirectory() as temp_dir:
            out_path = os.path.join(temp_dir, "spec.bin")
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = assembler_main([SPEC_TESTS_PATH, out_path, "--test"])
            self.assertEqual(code, EXIT_SUCCESS)
            self.assertEqual(buffer.getvalue(), EXPECTED_TEST_MODE_OUTPUT)
            with open(out_path, "rb") as file_handle:
                self.assertEqual(file_handle.read(), EXPECTED_SPEC_BYTES)

    def test_cli_missing_input_returns_failure(self) -> None:
        """Verify CLI returns non-zero exit code for missing input file."""
        err_buffer = io.StringIO()
        with redirect_stderr(err_buffer):
            code = assembler_main(["missing_file.json", "out.bin"])
        self.assertEqual(code, EXIT_FAILURE)
        self.assertIn("Assembler error", err_buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
