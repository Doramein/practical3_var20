"""UVM Variant 20 interpreter with Harvard memory model and JSON dump."""

import argparse
import json
import os
import sys
from typing import Any, Optional

from src.encoder import decode_instruction, split_code_memory
from src.errors import InterpreterError, UvmError
from src.isa import (
    DATA_MEMORY_SIZE,
    Instruction,
    MAX_MEM_ADDR,
    MIN_MEM_ADDR,
    OPCODE_DIV,
    OPCODE_LOAD_CONST,
    OPCODE_READ_MEM,
    OPCODE_WRITE_MEM,
    REGISTER_COUNT,
)


EXIT_SUCCESS = 0
EXIT_FAILURE = 1
INITIAL_CELL_VALUE = 0
RANGE_PARTS_COUNT = 2
RANGE_INCLUSIVE_STEP = 1
JSON_INDENT = 2
RANGE_SEPARATOR = ":"


class UvmMachine:
    """Virtual machine implementing Harvard architecture for Variant 20."""

    def __init__(self, memory_size: int = DATA_MEMORY_SIZE) -> None:
        """Initialize separate code memory, data memory, and registers."""
        self.code_memory: list[bytes] = []
        self.data_memory: list[int] = [INITIAL_CELL_VALUE] * memory_size
        self.registers: list[int] = [INITIAL_CELL_VALUE] * REGISTER_COUNT

    def load_program(self, binary_data: bytes) -> None:
        """Load encoded machine instructions into isolated code memory."""
        self.code_memory = split_code_memory(binary_data)

    def _validate_data_address(self, address: int) -> int:
        """Validate that a data memory address falls within memory bounds."""
        upper_bound = len(self.data_memory) - RANGE_INCLUSIVE_STEP
        if address < MIN_MEM_ADDR or address > upper_bound:
            raise InterpreterError(
                f"Data memory address out of bounds: {address}"
            )
        return address

    def _exec_load_const(self, instruction: Instruction) -> None:
        """Execute load_const: write constant C into register B."""
        self.registers[instruction.field_b] = instruction.field_c

    def _exec_read_mem(self, instruction: Instruction) -> None:
        """Execute read_mem: load data_memory[R[B]] into register C."""
        address = self._validate_data_address(
            self.registers[instruction.field_b]
        )
        self.registers[instruction.field_c] = self.data_memory[address]

    def _exec_write_mem(self, instruction: Instruction) -> None:
        """Execute write_mem: store register B into data_memory[C]."""
        address = self._validate_data_address(instruction.field_c)
        self.data_memory[address] = self.registers[instruction.field_b]

    def execute_instruction(self, instruction: Instruction) -> None:
        """Dispatch a single decoded instruction to its execution handler."""
        if instruction.opcode == OPCODE_LOAD_CONST:
            self._exec_load_const(instruction)
            return
        if instruction.opcode == OPCODE_READ_MEM:
            self._exec_read_mem(instruction)
            return
        if instruction.opcode == OPCODE_WRITE_MEM:
            self._exec_write_mem(instruction)
            return
        if instruction.opcode == OPCODE_DIV:
            raise InterpreterError(
                "ALU division command is not implemented in Stage 3"
            )
        raise InterpreterError(f"Unsupported opcode: {instruction.opcode}")

    def run(self) -> None:
        """Fetch, decode, and execute all commands in code memory."""
        for raw_command in self.code_memory:
            instruction = decode_instruction(raw_command)
            self.execute_instruction(instruction)

    def dump_memory(self, start: int, end: int) -> dict[str, Any]:
        """Return a JSON-serializable memory dump for [start, end]."""
        self._validate_data_address(start)
        self._validate_data_address(end)
        if start > end:
            raise InterpreterError(
                f"Invalid dump range: start ({start}) > end ({end})"
            )
        memory_slice = {
            str(addr): self.data_memory[addr]
            for addr in range(start, end + RANGE_INCLUSIVE_STEP)
        }
        return {
            "range": {"start": start, "end": end},
            "memory": memory_slice,
        }


def parse_memory_range(range_text: str) -> tuple[int, int]:
    """Parse an inclusive memory range string formatted as 'start:end'."""
    parts = range_text.split(RANGE_SEPARATOR)
    if len(parts) != RANGE_PARTS_COUNT:
        raise InterpreterError(
            f"Memory range must follow 'start:end' format, got '{range_text}'"
        )
    try:
        start = int(parts[MIN_MEM_ADDR].strip())
        end = int(parts[RANGE_INCLUSIVE_STEP].strip())
    except ValueError as err:
        raise InterpreterError(
            f"Memory range bounds must be integers: '{range_text}'"
        ) from err
    if start < MIN_MEM_ADDR or end > MAX_MEM_ADDR or start > end:
        raise InterpreterError(
            f"Memory range out of bounds [0, {MAX_MEM_ADDR}]: '{range_text}'"
        )
    return start, end


def read_binary_file(binary_path: str) -> bytes:
    """Read assembled machine code bytes from disk."""
    try:
        with open(binary_path, "rb") as file_handle:
            return file_handle.read()
    except OSError as err:
        raise InterpreterError(
            f"Failed to read binary '{binary_path}': {err}"
        ) from err


def write_json_dump(dump_path: str, payload: dict[str, Any]) -> None:
    """Serialize memory dump dictionary to a formatted JSON file."""
    if not dump_path.strip():
        raise InterpreterError("Dump output path must not be empty")
    parent_dir = os.path.dirname(dump_path)
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)
    try:
        with open(dump_path, "w", encoding="utf-8") as file_handle:
            json.dump(payload, file_handle, indent=JSON_INDENT)
            file_handle.write("\n")
    except OSError as err:
        raise InterpreterError(
            f"Failed to write dump '{dump_path}': {err}"
        ) from err


def build_arg_parser() -> argparse.ArgumentParser:
    """Create the command-line argument parser for the interpreter."""
    parser = argparse.ArgumentParser(
        description="Execute a Variant 20 UVM binary and export JSON dump."
    )
    parser.add_argument(
        "binary_path",
        help="Path to the assembled binary program file.",
    )
    parser.add_argument(
        "dump_path",
        help="Path to the output JSON memory dump file.",
    )
    parser.add_argument(
        "memory_range",
        help="Inclusive data memory range to dump in 'start:end' format.",
    )
    return parser


def run_interpreter(
    binary_path: str, dump_path: str, range_text: str
) -> dict[str, Any]:
    """Load binary, execute program on UVM, and save JSON memory dump."""
    start, end = parse_memory_range(range_text)
    binary_data = read_binary_file(binary_path)
    machine = UvmMachine()
    machine.load_program(binary_data)
    machine.run()
    dump_payload = machine.dump_memory(start, end)
    write_json_dump(dump_path, dump_payload)
    return dump_payload


def main(argv: Optional[list[str]] = None) -> int:
    """Run the interpreter CLI entrypoint."""
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    try:
        run_interpreter(args.binary_path, args.dump_path, args.memory_range)
    except UvmError as err:
        sys.stderr.write(f"Interpreter error: {err}\n")
        return EXIT_FAILURE
    return EXIT_SUCCESS


if __name__ == "__main__":
    sys.exit(main())
