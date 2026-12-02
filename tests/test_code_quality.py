"""Automated repository and code quality compliance tests."""

import ast
import os
import re
import subprocess
import tokenize
import unittest


MAX_FILE_LINES = 1000
MAX_PY_LINE_LENGTH = 80
MAX_TEXT_LINE_LENGTH = 120
MAX_FUNC_LINES = 40
MAX_FUNC_ARGS = 7
MAX_CYCLOMATIC_COMPLEXITY = 10
BASE_COMPLEXITY = 1
COMPLEXITY_STEP = 1
LINE_NUMBER_OFFSET = 1
ZERO_EXIT_CODE = 0
NULL_BYTE = b"\x00"

SNAKE_CASE_REGEX = r"^_{0,2}[a-z][a-z0-9_]*$"
UPPER_CASE_REGEX = r"^_?[A-Z][A-Z0-9_]*$"
PASCAL_CASE_REGEX = r"^[A-Z][a-zA-Z0-9]*$"
CONVENTIONAL_COMMIT_REGEX = (
    r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)"
    r"(\([a-z0-9_-]+\))?!?: .+"
)

REQUIRED_ROOT_FILES = (
    "README.md",
    ".gitignore",
    "run.sh",
    "run.bat",
)
REQUIRED_DIRS = ("src", "tests")
TEXT_DIRS = ("src", "tests", "examples")
FORBIDDEN_EXTENSIONS = (
    ".zip",
    ".tar",
    ".gz",
    ".tgz",
    ".rar",
    ".7z",
    ".bin",
    ".exe",
    ".dll",
    ".so",
    ".dylib",
    ".pyc",
    ".pyo",
    ".pyd",
    ".pdf",
)
FORBIDDEN_PATH_PARTS = frozenset(
    {
        "__pycache__",
        "build",
        "dist",
        ".vscode",
        ".idea",
        ".vs",
        ".pytest_cache",
    }
)
BRANCH_NODES = (
    ast.If,
    ast.While,
    ast.For,
    ast.AsyncFor,
    ast.ExceptHandler,
    ast.With,
    ast.AsyncWith,
    ast.IfExp,
)


def _calc_complexity(node: ast.AST) -> int:
    """Calculate cyclomatic complexity of an AST function node."""
    complexity = BASE_COMPLEXITY
    for child in ast.walk(node):
        if isinstance(child, BRANCH_NODES):
            complexity += COMPLEXITY_STEP
        elif isinstance(child, ast.BoolOp):
            complexity += len(child.values) - COMPLEXITY_STEP
        elif isinstance(child, ast.comprehension):
            complexity += len(child.ifs)
    return complexity


def _collect_python_files() -> list[str]:
    """Collect all Python source files under src and tests directories."""
    py_files: list[str] = []
    for root_dir in REQUIRED_DIRS:
        for root, _, files in os.walk(root_dir):
            for fname in files:
                if fname.endswith(".py"):
                    py_files.append(os.path.join(root, fname))
    return py_files


def _collect_text_files() -> list[str]:
    """Collect repository text files for line count and width checks."""
    files_list = [name for name in REQUIRED_ROOT_FILES if os.path.isfile(name)]
    for root_dir in TEXT_DIRS:
        if not os.path.isdir(root_dir):
            continue
        for root, _, files in os.walk(root_dir):
            for fname in files:
                if not fname.endswith(".pyc"):
                    files_list.append(os.path.join(root, fname))
    return files_list


def _is_numeric_literal(node: ast.AST) -> bool:
    """Return whether an AST node is a raw numeric literal."""
    if isinstance(node, ast.Constant):
        return isinstance(node.value, (int, float))
    if isinstance(node, ast.UnaryOp) and isinstance(
        node.op, (ast.UAdd, ast.USub)
    ):
        return isinstance(node.operand, ast.Constant) and isinstance(
            node.operand.value, (int, float)
        )
    return False


def _check_import_aliases(
    tree: ast.AST, path: str, pattern: re.Pattern[str]
) -> list[str]:
    """Verify that all import aliases follow snake_case naming."""
    errors: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                if alias.asname and not pattern.match(alias.asname):
                    errors.append(
                        f"Alias '{alias.asname}' in {path}:{node.lineno}"
                    )
    return errors


def _check_symbol_names(
    tree: ast.AST,
    path: str,
    snake_re: re.Pattern[str],
    pascal_re: re.Pattern[str],
) -> list[str]:
    """Verify function, argument, and class names follow PEP8 conventions."""
    errors: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not snake_re.match(node.name):
                errors.append(f"Function '{node.name}' in {path}:{node.lineno}")
            all_args = (
                node.args.posonlyargs + node.args.args + node.args.kwonlyargs
            )
            for arg in all_args:
                if not snake_re.match(arg.arg):
                    errors.append(f"Arg '{arg.arg}' in {path}:{node.lineno}")
        elif isinstance(node, ast.ClassDef):
            if not pascal_re.match(node.name):
                errors.append(f"Class '{node.name}' in {path}:{node.lineno}")
    return errors


def _check_module_assignments(
    tree: ast.Module,
    path: str,
    snake_re: re.Pattern[str],
    upper_re: re.Pattern[str],
) -> list[str]:
    """Verify top-level assignments use snake_case or UPPER_SNAKE_CASE."""
    errors: list[str] = []
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign):
            for target in stmt.targets:
                if isinstance(target, ast.Name):
                    valid = snake_re.match(target.id) or upper_re.match(
                        target.id
                    )
                    if not valid:
                        errors.append(
                            f"Assign '{target.id}' in {path}:{stmt.lineno}"
                        )
    return errors


def _check_local_assignments(
    tree: ast.AST, path: str, snake_re: re.Pattern[str]
) -> list[str]:
    """Verify assigned local variable names inside functions use snake_case."""
    errors: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for child in ast.walk(node):
                if isinstance(child, ast.Name) and isinstance(
                    child.ctx, ast.Store
                ):
                    if child.id != "_" and not snake_re.match(child.id):
                        errors.append(
                            f"Local '{child.id}' in {path}:{child.lineno}"
                        )
    return errors


def _run_git(args: list[str]) -> list[str]:
    """Execute a git command and return output lines."""
    result = subprocess.run(
        ["git", *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != ZERO_EXIT_CODE:
        return []
    return [line for line in result.stdout.splitlines() if line]


class TestCodeQuality(unittest.TestCase):
    """Verifies repository structure, git hygiene, and code constraints."""

    def test_repository_structure(self) -> None:
        """Rules C1-C5: required files and directories exist."""
        for fname in REQUIRED_ROOT_FILES:
            self.assertTrue(os.path.isfile(fname), f"Missing {fname}")
        for dname in REQUIRED_DIRS:
            self.assertTrue(os.path.isdir(dname), f"Missing {dname}")

    def test_conventional_commits(self) -> None:
        """Rule C6: git commits conform to Conventional/Scoped Commits."""
        if not os.path.isdir(".git"):
            return
        pattern = re.compile(CONVENTIONAL_COMMIT_REGEX)
        for subject in _run_git(["log", "--format=%s"]):
            self.assertRegex(subject, pattern, f"Bad commit: {subject}")

    def test_no_generated_or_binary_tracked_files(self) -> None:
        """Rules Г1-Г5: no archives, binaries, caches, or IDE files tracked."""
        if not os.path.isdir(".git"):
            return
        for rel_path in _run_git(["ls-files"]):
            lower_path = rel_path.lower()
            parts = set(rel_path.replace("\\", "/").split("/"))
            self.assertFalse(
                parts & FORBIDDEN_PATH_PARTS, f"Forbidden dir in {rel_path}"
            )
            self.assertFalse(
                lower_path.endswith(FORBIDDEN_EXTENSIONS),
                f"Forbidden tracked file: {rel_path}",
            )
            if os.path.isfile(rel_path):
                with open(rel_path, "rb") as file_handle:
                    self.assertNotIn(
                        NULL_BYTE,
                        file_handle.read(),
                        f"Binary content in {rel_path}",
                    )

    def test_file_and_line_lengths(self) -> None:
        """Rules P1, P2, P6: check file line counts and line widths."""
        for path in _collect_text_files():
            with open(path, "r", encoding="utf-8") as file_handle:
                lines = file_handle.read().splitlines()
            self.assertLessEqual(
                len(lines), MAX_FILE_LINES, f"{path} exceeds 1000 lines"
            )
            limit = (
                MAX_PY_LINE_LENGTH
                if path.endswith(".py")
                else MAX_TEXT_LINE_LENGTH
            )
            for idx, line in enumerate(lines, start=LINE_NUMBER_OFFSET):
                self.assertLessEqual(
                    len(line), limit, f"Line {idx} in {path} too long"
                )

    def test_function_metrics_and_docstrings(self) -> None:
        """Rules F1, A1, K1: check length, arg count, and docstrings."""
        for path in _collect_python_files():
            with open(path, "r", encoding="utf-8") as file_handle:
                tree = ast.parse(file_handle.read(), filename=path)
            self.assertIsNotNone(
                ast.get_docstring(tree), f"Module {path} missing docstring"
            )
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    self.assertIsNotNone(ast.get_docstring(node))
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    total_args = (
                        len(node.args.args)
                        + len(node.args.posonlyargs)
                        + len(node.args.kwonlyargs)
                    )
                    self.assertLessEqual(total_args, MAX_FUNC_ARGS)
                    lines = (node.end_lineno - node.lineno) + LINE_NUMBER_OFFSET
                    self.assertLessEqual(lines, MAX_FUNC_LINES)
                    self.assertIsNotNone(ast.get_docstring(node))

    def test_cyclomatic_complexity(self) -> None:
        """Rule Ц1: function cyclomatic complexity must not exceed 10."""
        for path in _collect_python_files():
            with open(path, "r", encoding="utf-8") as file_handle:
                tree = ast.parse(file_handle.read(), filename=path)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    complexity = _calc_complexity(node)
                    self.assertLessEqual(
                        complexity,
                        MAX_CYCLOMATIC_COMPLEXITY,
                        f"{node.name} in {path}: complexity {complexity}",
                    )

    def test_no_magic_numbers_in_comparisons(self) -> None:
        """Rule M1: raw numeric literals are forbidden in comparisons."""
        for path in _collect_python_files():
            with open(path, "r", encoding="utf-8") as file_handle:
                tree = ast.parse(file_handle.read(), filename=path)
            for node in ast.walk(tree):
                if isinstance(node, ast.Compare):
                    operands = [node.left] + node.comparators
                    for item in operands:
                        self.assertFalse(
                            _is_numeric_literal(item),
                            f"Magic number in {path}:{node.lineno}",
                        )

    def test_no_inline_comments(self) -> None:
        """Rule K1: Python code uses docstrings instead of # comments."""
        for path in _collect_python_files():
            with open(path, "rb") as file_handle:
                for tok in tokenize.tokenize(file_handle.readline):
                    self.assertNotEqual(
                        tok.type,
                        tokenize.COMMENT,
                        f"Comment '{tok.string}' in {path}:{tok.start[0]}",
                    )

    def test_pep8_naming(self) -> None:
        """Rule И1: symbols and import aliases follow PEP8 conventions."""
        snake_re = re.compile(SNAKE_CASE_REGEX)
        upper_re = re.compile(UPPER_CASE_REGEX)
        pascal_re = re.compile(PASCAL_CASE_REGEX)
        for path in _collect_python_files():
            with open(path, "r", encoding="utf-8") as file_handle:
                tree = ast.parse(file_handle.read(), filename=path)
            self.assertEqual(_check_import_aliases(tree, path, snake_re), [])
            self.assertEqual(
                _check_symbol_names(tree, path, snake_re, pascal_re), []
            )
            self.assertEqual(
                _check_module_assignments(tree, path, snake_re, upper_re), []
            )
            self.assertEqual(_check_local_assignments(tree, path, snake_re), [])


if __name__ == "__main__":
    unittest.main()
