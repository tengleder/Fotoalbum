"""AST-based tests enforcing layer boundaries and small module sizes."""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PACKAGE_ROOT = PROJECT_ROOT / "fotoalbum"
MAX_PRODUCTION_MODULE_LINES: int = 200

FORBIDDEN_IMPORTS: dict[str, tuple[str, ...]] = {
    "domain": (
        "PySide6",
        "fotoalbum.application",
        "fotoalbum.infrastructure",
        "fotoalbum.ui",
    ),
    "application": (
        "PySide6",
        "fotoalbum.infrastructure",
        "fotoalbum.ui",
    ),
    "infrastructure": (
        "PySide6",
        "fotoalbum.ui",
    ),
    "ui": ("fotoalbum.infrastructure",),
}


def _collect_imports(file_path: Path, current_package: str) -> set[str]:
    tree = ast.parse(file_path.read_text(encoding="utf-8"), filename=str(file_path))
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module is not None:
                imports.add(node.module)
            elif node.level > 0:
                parts = current_package.split(".")
                base_parts = parts[: max(0, len(parts) - (node.level - 1))]
                if node.module:
                    imports.add(".".join([*base_parts, node.module]))
                elif base_parts:
                    imports.add(".".join(base_parts))
    return imports


def _is_forbidden(module_name: str, forbidden_prefixes: tuple[str, ...]) -> bool:
    return any(
        module_name == prefix or module_name.startswith(f"{prefix}.")
        for prefix in forbidden_prefixes
    )


class ArchitectureBoundaryTests(unittest.TestCase):
    def test_layer_dependencies_are_strictly_one_way(self) -> None:
        violations: list[str] = []

        for layer, forbidden in FORBIDDEN_IMPORTS.items():
            layer_dir = PACKAGE_ROOT / layer
            self.assertTrue(layer_dir.is_dir(), f"Missing layer directory: {layer_dir}")
            for file_path in sorted(layer_dir.rglob("*.py")):
                rel_parts = file_path.relative_to(PROJECT_ROOT).with_suffix("").parts
                current_package = ".".join(rel_parts[:-1])
                for imported in sorted(_collect_imports(file_path, current_package)):
                    if _is_forbidden(imported, forbidden):
                        rel = file_path.relative_to(PROJECT_ROOT)
                        violations.append(f"{rel} imports forbidden module {imported}")

        self.assertEqual(violations, [], "\n".join(violations))

    def test_production_modules_stay_small(self) -> None:
        oversized: list[str] = []
        candidates = [PROJECT_ROOT / "main.py", *sorted(PACKAGE_ROOT.rglob("*.py"))]

        for file_path in candidates:
            line_count = len(file_path.read_text(encoding="utf-8").splitlines())
            if line_count > MAX_PRODUCTION_MODULE_LINES:
                rel = file_path.relative_to(PROJECT_ROOT)
                oversized.append(
                    f"{rel}: {line_count} lines (limit {MAX_PRODUCTION_MODULE_LINES})"
                )

        self.assertEqual(oversized, [], "\n".join(oversized))


if __name__ == "__main__":
    unittest.main()
