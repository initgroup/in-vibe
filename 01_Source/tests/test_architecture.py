import ast
import unittest
from pathlib import Path


class DependencyBoundary(unittest.TestCase):
    def test_domain_is_independent_of_web_and_database(self):
        root = Path(__file__).resolve().parents[1]
        tree = ast.parse((root / "app/domain.py").read_text(encoding="utf-8"))
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                modules.add((node.module or "").split(".")[0])
        self.assertFalse(
            modules.intersection({"fastapi", "starlette", "psycopg", "psycopg_pool", "app"})
        )
