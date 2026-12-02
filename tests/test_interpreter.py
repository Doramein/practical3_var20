"""Unit and CLI tests for the Stage 3 UVM Variant 20 interpreter."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

from src.assembler import main as assembler_main
from src.encoder import decode_instruction, encode_program
from src.errors import DecodeError, InterpreterError
from src.interpreter import (
    UvmMachine,
    main as interpreter_main,
    parse_memory_range,
)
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
from src.main import main as cli_main


EXIT_SUCCESS = 0
EXIT_FAILURE = 1
COPY_ARRAY_PATH = os.path.join("examples", "copy_array.json")


class TestInterpreterStage3(unittest.TestCase):
    """Tests decoding, memory isolation, basic commands, and JSON dump."""

    def test_decode_roundtrip_all_instructions(self) -> None:
        """Verify encoding then decoding preserves every Variant 20 field."""
        sample = [
            Instruction(OP_LOAD_CONST, OPCODE_LOAD_CONST, 0, 276),
            Instruction(OP_LOAD_CONST, OPCODE_LOAD_CONST, 4, -500),
            Instruction(OP_READ_MEM, OPCODE_READ_MEM, 6, 10),
            Instruction(OP_WRITE_MEM, OPCODE_WRITE_MEM, 1, 462),
            Instruction(OP_DIV, OPCODE_DIV, 5, 15),
        ]
        binary_data = encode_program(sample)
        machine = UvmMachine()
        machine.load_program(binary_data)
        decoded = [decode_instruction(chunk) for chunk in machine.code_memory]
        self.assertEqual(decoded, sample)

    def test_decode_rejects_invalid_length_and_opcode(self) -> None:
        """Verify truncated binaries and unknown opcodes raise DecodeError."""
        machine = UvmMachine()
        with self.assertRaises(DecodeError):
            machine.load_program(bytes([0x02, 0x8A, 0x00]))
        with self.assertRaises(DecodeError):
            decode_instruction(bytes([0x03, 0x00, 0x00, 0x00, 0x00]))

    def test_harvard_memory_separation(self) -> None:
        """Verify writing to data memory does not modify code memory."""
        program = [
            Instruction(OP_LOAD_CONST, OPCODE_LOAD_CONST, 0, 999),
            Instruction(OP_WRITE_MEM, OPCODE_WRITE_MEM, 0, 0),
        ]
        binary_data = encode_program(program)
        machine = UvmMachine()
        machine.load_program(binary_data)
        original_code = list(machine.code_memory)
        machine.run()
        self.assertEqual(machine.code_memory, original_code)
        self.assertEqual(machine.data_memory[0], 999)

    def test_read_mem_out_of_bounds_raises_error(self) -> None:
        """Verify indirect read outside data memory bounds fails cleanly."""
        program = [
            Instruction(OP_LOAD_CONST, OPCODE_LOAD_CONST, 1, 3000),
            Instruction(OP_READ_MEM, OPCODE_READ_MEM, 1, 2),
        ]
        machine = UvmMachine()
        machine.load_program(encode_program(program))
        with self.assertRaises(InterpreterError):
            machine.run()

    def test_div_not_implemented_in_stage3(self) -> None:
        """Verify ALU div raises InterpreterError in Stage 3 scope."""
        program = [Instruction(OP_DIV, OPCODE_DIV, 1, 2)]
        machine = UvmMachine()
        machine.load_program(encode_program(program))
        with self.assertRaises(InterpreterError):
            machine.run()

    def test_parse_memory_range_validation(self) -> None:
        """Verify memory range parser validates syntax and address bounds."""
        self.assertEqual(parse_memory_range("0:14"), (0, 14))
        for bad_range in ("10", "5:2", "-1:5", "0:2048", "a:b"):
            with self.assertRaises(InterpreterError):
                parse_memory_range(bad_range)

    def test_stage3_copy_array_program_end_to_end(self) -> None:
        """Assemble and run copy_array.json, then verify JSON memory dump."""
        with tempfile.TemporaryDirectory() as temp_dir:
            bin_path = os.path.join(temp_dir, "copy.bin")
            dump_path = os.path.join(temp_dir, "dump.json")
            with redirect_stdout(io.StringIO()):
                asm_code = assembler_main([COPY_ARRAY_PATH, bin_path])
            self.assertEqual(asm_code, EXIT_SUCCESS)
            run_code = interpreter_main([bin_path, dump_path, "0:14"])
            self.assertEqual(run_code, EXIT_SUCCESS)
            with open(dump_path, "r", encoding="utf-8") as file_handle:
                dump = json.load(file_handle)
            expected_mem = {
                "0": 11,
                "1": 22,
                "2": 33,
                "3": 44,
                "4": 55,
                "5": 0,
                "6": 0,
                "7": 0,
                "8": 0,
                "9": 0,
                "10": 11,
                "11": 22,
                "12": 33,
                "13": 44,
                "14": 55,
            }
            self.assertEqual(dump["range"], {"start": 0, "end": 14})
            self.assertEqual(dump["memory"], expected_mem)

    def test_subprocess_unified_cli_copy_array(self) -> None:
        """Verify assembler and interpreter execution via src.main CLI."""
        with tempfile.TemporaryDirectory() as temp_dir:
            bin_path = os.path.join(temp_dir, "copy.bin")
            dump_path = os.path.join(temp_dir, "dump.json")
            base_cmd = [sys.executable, "-m", "src.main"]
            asm_proc = subprocess.run(
                [*base_cmd, "asm", COPY_ARRAY_PATH, bin_path],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(asm_proc.returncode, EXIT_SUCCESS)
            self.assertIn("Binary size: 125 bytes", asm_proc.stdout)
            run_proc = subprocess.run(
                [*base_cmd, "run", bin_path, dump_path, "10:14"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(run_proc.returncode, EXIT_SUCCESS)
            with open(dump_path, "r", encoding="utf-8") as file_handle:
                dump = json.load(file_handle)
            self.assertEqual(dump["memory"]["14"], 55)

    def test_unified_cli_usage_errors(self) -> None:
        """Verify unified CLI handles missing or unknown subcommands."""
        err_missing = io.StringIO()
        with redirect_stderr(err_missing):
            self.assertEqual(cli_main([]), EXIT_FAILURE)
        self.assertIn("Usage:", err_missing.getvalue())

        err_unknown = io.StringIO()
        with redirect_stderr(err_unknown):
            self.assertEqual(cli_main(["unknown"]), EXIT_FAILURE)
        self.assertIn("Unknown command", err_unknown.getvalue())

    def test_cli_missing_binary_returns_failure(self) -> None:
        """Verify interpreter CLI returns failure on missing binary file."""
        err_buffer = io.StringIO()
        with redirect_stderr(err_buffer):
            code = interpreter_main(["missing.bin", "dump.json", "0:5"])
        self.assertEqual(code, EXIT_FAILURE)
        self.assertIn("Interpreter error", err_buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
