"""Deterministic AST-based Python code quality and static security analyzer."""

import ast
from pathlib import Path
from typing import Any

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".next"}


def _branch_complexity(node: ast.AST) -> int:
    """Estimate cyclomatic-style branch complexity for an AST function."""
    score = 1
    for child in ast.walk(node):
        if isinstance(child, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.With, ast.AsyncWith, ast.BoolOp)):
            score += 1
    return score


def analyze_local_python_quality(local_path: Path) -> dict[str, Any]:
    """Inspect local Python files using AST for complexity, docstrings, bare excepts, and unsafe calls."""
    py_files = [
        p
        for p in local_path.rglob("*.py")
        if not (set(p.relative_to(local_path).parts) & SKIP_DIRS)
    ][:200]

    total_functions = 0
    complex_functions: list[dict[str, Any]] = []
    long_functions: list[dict[str, Any]] = []
    bare_excepts: list[dict[str, Any]] = []
    unsafe_calls: list[dict[str, Any]] = []
    missing_docstrings = 0

    for file_path in py_files:
        rel = file_path.relative_to(local_path).as_posix()
        try:
            source = file_path.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(source, filename=rel)
        except (OSError, SyntaxError):
            continue

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                total_functions += 1
                if not node.name.startswith("_") and ast.get_docstring(node) is None:
                    missing_docstrings += 1
                comp = _branch_complexity(node)
                if comp >= 10:
                    complex_functions.append({"file": rel, "function": node.name, "complexity": comp, "line": node.lineno})
                end_line = getattr(node, "end_lineno", node.lineno) or node.lineno
                length = end_line - node.lineno + 1
                if length > 60:
                    long_functions.append({"file": rel, "function": node.name, "lines": length, "line": node.lineno})
            elif isinstance(node, ast.ExceptHandler) and node.type is None:
                bare_excepts.append({"file": rel, "line": node.lineno})
            elif isinstance(node, ast.Call):
                func = node.func
                if isinstance(func, ast.Name) and func.id in ("eval", "exec"):
                    unsafe_calls.append({"file": rel, "line": node.lineno, "call": func.id})
                elif isinstance(func, ast.Attribute) and func.attr in ("run", "Popen", "call"):
                    for kw in node.keywords:
                        if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                            unsafe_calls.append({"file": rel, "line": node.lineno, "call": f"{func.attr}(shell=True)"})

    return {
        "python_files_analyzed": len(py_files),
        "total_functions": total_functions,
        "complex_functions_count": len(complex_functions),
        "long_functions_count": len(long_functions),
        "bare_excepts_count": len(bare_excepts),
        "missing_public_docstrings": missing_docstrings,
        "unsafe_calls": unsafe_calls[:20],
        "complex_functions": complex_functions[:10],
    }
