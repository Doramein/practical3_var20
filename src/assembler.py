"""CLI assembler for UVM Variant 20 (JSON assembly to binary machine code)."""

import argparse
import os
import sys
from typing import Optional

from src.encoder import encode_program, format_machine_code
from src.errors import AssemblerError, UvmError
from src.isa import Instruction
from src.parser import parse_json_file


EXIT_SUCCESS = 0
EXIT_FAILURE = 1


def build_arg_parser() -> argparse.ArgumentParser:
    """Create the command-line argument parser for the assembler."""
    parser = argparse.ArgumentParser(
        description="Assemble a Variant 20 JSON program into binary UVM code."
    )
    parser.add_argument(
        "input_path",
        help="Path to the input JSON assembly source file.",
    )
    parser.add_argument(
        "output_path",
        help="Path to the output binary file.",
    )
    parser.add_argument(
        "-t",
        "--test",
        action="store_true",
        help="Print assembled machine code in specification hex byte format.",
    )
    return parser


def assemble_to_ir(input_path: str) -> list[Instruction]:
    """Parse an assembly file into intermediate representation."""
    return parse_json_file(input_path)


def write_binary_file(output_path: str, binary_data: bytes) -> None:
    """Write machine code bytes to the target binary file path."""
    if not output_path.strip():
        raise AssemblerError("Output binary path must not be empty")
    parent_dir = os.path.dirname(output_path)
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)
    try:
        with open(output_path, "wb") as file_handle:
            file_handle.write(binary_data)
    except OSError as err:
        raise AssemblerError(
            f"Failed to write '{output_path}': {err}"
        ) from err


def run_assembler(
    input_path: str, output_path: str, test_mode: bool = False
) -> bytes:
    """Assemble JSON source into machine code, save binary, and report size."""
    instructions = assemble_to_ir(input_path)
    binary_data = encode_program(instructions)
    write_binary_file(output_path, binary_data)
    sys.stdout.write(f"Binary size: {len(binary_data)} bytes\n")
    if test_mode:
        formatted = format_machine_code(binary_data)
        if formatted:
            sys.stdout.write(f"{formatted}\n")
    return binary_data


def main(argv: Optional[list[str]] = None) -> int:
    """Run the assembler CLI entrypoint."""
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    try:
        run_assembler(args.input_path, args.output_path, args.test)
    except UvmError as err:
        sys.stderr.write(f"Assembler error: {err}\n")
        return EXIT_FAILURE
    return EXIT_SUCCESS


if __name__ == "__main__":
    sys.exit(main())
