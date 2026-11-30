import unittest
from pathlib import Path

from harness.security import inspect_project, inspect_source

ROOT = Path(__file__).resolve().parents[1]


class ProjectPolicyTests(unittest.TestCase):
    def test_application_satisfies_project_policy(self):
        self.assertEqual(inspect_project(ROOT), [])

    def test_domain_cannot_import_adapter_absolutely_or_relatively(self):
        for statement in ("from fastapi import Request", "from . import repository"):
            with self.subTest(statement=statement):
                findings = inspect_source("src/domain.py", statement)
                self.assertEqual([f["rule"] for f in findings], ["domain_depends_on_adapter"])

    def test_http_handler_cannot_issue_sql_directly(self):
        found = inspect_source("src/main.py", "def route(conn):\n    return conn.execute('SELECT 1')")
        self.assertEqual(found[0]["rule"], "http_handler_executes_sql")

    def test_repository_cannot_call_the_http_layer(self):
        found = inspect_source("src/repository.py", "from src import main")
        self.assertEqual(found[0]["rule"], "repository_depends_on_web")

    def test_credential_finding_and_sensitive_log_never_return_source_value(self):
        marker = "deterministic-demo-value"
        source = f"password = '{marker}'\nlogger.info(password)"
        found = inspect_source("src/config.py", source)
        self.assertEqual([item["rule"] for item in found], ["credential_literal", "sensitive_value_logged"])
        self.assertNotIn(marker, str(found))

    def test_missing_source_is_an_explicit_failure(self):
        found = inspect_source("src/main.py", "def missing_colon()")
        self.assertEqual(found[0]["rule"], "python_syntax")
