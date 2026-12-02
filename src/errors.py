"""Custom exception hierarchy for the Variant 20 UVM toolchain."""


class UvmError(Exception):
    """Base exception for all UVM assembler and interpreter errors."""


class AssemblerError(UvmError):
    """Raised when JSON assembly parsing or encoding fails."""


class DecodeError(UvmError):
    """Raised when decoding machine code bytes fails."""


class InterpreterError(UvmError):
    """Raised when executing a UVM program encounters a runtime error."""
