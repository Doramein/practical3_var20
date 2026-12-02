"""CLI assembler for UVM Variant 20 (Stage 1: JSON to IR translation)."""

import argparse
import sys
from typing import Optional

from src.errors import AssemblerError, UvmError
from src.isa import Instruction, format_ir_program
from src.parser import parse_json_file


EXIT_SUCCESS = 0
EXIT_FAILURE = 1


def build_arg_parser() -> argparse.ArgumentParser:
    """Create the command-line argument parser for the assembler."""
    parser = argparse.ArgumentParser(
        description="Assemble a Variant 20 JSON program into UVM format."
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
        help="Enable test mode output.",
    )
    return parser


def assemble_to_ir(input_path: str) -> list[Instruction]:
    """Parse an assembly file into intermediate representation."""
    return parse_json_file(input_path)


def run_assembler(
    input_path: str, output_path: str, test_mode: bool = False
) -> list[Instruction]:
    """Execute Stage 1 assembly and print IR when test mode is active."""
    if not output_path.strip():
        raise AssemblerError("Output binary path must not be empty")
    instructions = assemble_to_ir(input_path)
    if test_mode:
        output_text = format_ir_program(instructions)
        if output_text:
            sys.stdout.write(f"{output_text}\n")
    return instructions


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
