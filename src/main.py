"""Unified CLI entrypoint for the Variant 20 UVM toolchain."""

import os
import sys
from typing import Optional

_ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)

from src.assembler import main as assembler_main
from src.interpreter import main as interpreter_main


EXIT_FAILURE = 1
MIN_ARGS = 1
SUBCOMMAND_ASM = "asm"
SUBCOMMAND_RUN = "run"
USAGE_TEXT = (
    "Usage:\n"
    "  run.bat asm <input.json> <output.bin> [--test]\n"
    "  run.bat run <program.bin> <dump.json> <start:end>\n"
)


def main(argv: Optional[list[str]] = None) -> int:
    """Dispatch CLI subcommands to the assembler or interpreter."""
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) < MIN_ARGS:
        sys.stderr.write(USAGE_TEXT)
        return EXIT_FAILURE
    command = args[0]
    rest = args[1:]
    if command == SUBCOMMAND_ASM:
        return assembler_main(rest)
    if command == SUBCOMMAND_RUN:
        return interpreter_main(rest)
    sys.stderr.write(f"Unknown command: {command}\n{USAGE_TEXT}")
    return EXIT_FAILURE


if __name__ == "__main__":
    sys.exit(main())
