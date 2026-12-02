"""Unit and CLI tests for the Stage 1 UVM Variant 20 assembler."""

from contextlib import redirect_stderr, redirect_stdout
import io
import os
import unittest

from src.assembler import main as assembler_main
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
EXPECTED_IR_OUTPUT = (
    "A=2, B=0, C=276\n"
    "A=7, B=6, C=10\n"
    "A=5, B=1, C=462\n"
    "A=1, B=5, C=15\n"
)


class TestStage1Assembler(unittest.TestCase):
    """Tests JSON assembly parsing and Stage 1 IR test mode."""

    def test_parse_spec_tests_file(self) -> None:
        """Verify all four Variant 20 specification tests parse to exact IR."""
        instructions = parse_json_file(SPEC_TESTS_PATH)
        self.assertEqual(instructions, EXPECTED_SPEC_IR)

    def test_parse_plain_json_array(self) -> None:
        """Verify top-level JSON array syntax is accepted."""
        source = '[{"op": "load_const", "reg": 3, "const": -42}]'
        instructions = parse_json_source(source)
        self.assertEqual(
            instructions,
            [Instruction(OP_LOAD_CONST, OPCODE_LOAD_CONST, 3, -42)],
        )

    def test_reject_unknown_opcode(self) -> None:
        """Verify unknown operation names raise AssemblerError."""
        source = '[{"op": "noop", "reg": 0, "const": 1}]'
        with self.assertRaises(AssemblerError):
            parse_json_source(source)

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

    def test_cli_stage1_test_mode_output(self) -> None:
        """Verify Stage 1 CLI prints fields and values in test mode."""
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = assembler_main([SPEC_TESTS_PATH, "out.bin", "--test"])
        self.assertEqual(code, EXIT_SUCCESS)
        self.assertEqual(buffer.getvalue(), EXPECTED_IR_OUTPUT)

    def test_cli_missing_input_returns_failure(self) -> None:
        """Verify CLI returns non-zero exit code for missing input file."""
        err_buffer = io.StringIO()
        with redirect_stderr(err_buffer):
            code = assembler_main(["missing_file.json", "out.bin"])
        self.assertEqual(code, EXIT_FAILURE)
        self.assertIn("Assembler error", err_buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
