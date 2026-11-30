"""Small policy checks for this application. Findings never contain source text or values."""

import argparse
import ast
import json
import tokenize
from pathlib import Path

ADAPTERS = {"fastapi", "starlette", "psycopg", "psycopg_pool", "jinja2", "src"}
WEB = {"fastapi", "starlette", "jinja2", "src.main"}
SECRET_FIELDS = {"password", "pgpassword", "secret_key", "staff_key", "access_token", "api_key"}
LOG_FIELDS = SECRET_FIELDS | {"authorization", "cookie", "cookies", "headers", "csrf"}
LOG_CALLS = {"print", "debug", "info", "warning", "error", "critical", "exception", "log"}


def symbols(node):
    for item in ast.walk(node):
        if isinstance(item, ast.Name):
            yield item.id.lower()
        elif isinstance(item, ast.Attribute):
            yield item.attr.lower()
        elif isinstance(item, ast.Constant) and isinstance(item.value, str):
            yield item.value.lower()


def imports(node):
    if isinstance(node, ast.Import):
        return [item.name for item in node.names]
    if isinstance(node, ast.ImportFrom):
        base = ("src." if node.level else "") + (node.module or "")
        return [base] + [f"{base.rstrip('.')}.{item.name}" for item in node.names]
    return []


def inspect_source(relative, source):
    errors = []

    def finding(rule, line):
        errors.append({"rule": rule, "file": relative, "line": line})

    try:
        tree = ast.parse(source, filename=relative)
    except SyntaxError as exc:
        finding("python_syntax", exc.lineno or 0)
        return errors
    for node in ast.walk(tree):
        names = imports(node)
        if relative == "src/domain.py" and any(name.split(".")[0] in ADAPTERS for name in names):
            finding("domain_depends_on_adapter", node.lineno)
        if relative == "src/repository.py" and any(
            name in WEB or name.split(".")[0] in WEB for name in names
        ):
            finding("repository_depends_on_web", node.lineno)
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            value = node.value
            if (
                isinstance(value, ast.Constant)
                and isinstance(value.value, str)
                and value.value
                and any(SECRET_FIELDS.intersection(symbols(t)) for t in targets)
            ):
                finding("credential_literal", node.lineno)
        if not isinstance(node, ast.Call):
            continue
        call = node.func
        func = getattr(call, "attr", getattr(call, "id", ""))
        if relative == "src/main.py" and func in {"execute", "executemany"}:
            finding("http_handler_executes_sql", node.lineno)
        if func in LOG_CALLS and any(
            LOG_FIELDS.intersection(symbols(arg)) for arg in [*node.args, *node.keywords]
        ):
            finding("sensitive_value_logged", node.lineno)
    return errors


def inspect_project(root):
    app = Path(root) / "src"
    findings = []
    for name in ("domain.py", "repository.py", "main.py"):
        if not (app / name).is_file():
            findings.append({"rule": "required_app_file_missing", "file": "src/" + name, "line": 0})
    for path in sorted(app.rglob("*.py")):
        relative = path.relative_to(root).as_posix()
        try:
            with tokenize.open(path) as handle:
                source = handle.read()
        except (OSError, SyntaxError, UnicodeError):
            findings.append({"rule": "source_unreadable", "file": relative, "line": 0})
            continue
        findings.extend(inspect_source(relative, source))
    return findings


def main():
    parser = argparse.ArgumentParser(description="서비스 소스의 보안 및 계층 경계 규칙 검사")
    parser.add_argument("--json", action="store_true", help="규칙·파일·행만 JSON으로 출력")
    args = parser.parse_args()
    findings = inspect_project(Path(__file__).resolve().parents[1])
    status = "failed" if findings else "passed"
    if args.json:
        print(json.dumps({"status": status, "findings": findings}, ensure_ascii=True))
    else:
        print(f"project_policy: {status}")
        for item in findings:
            print(f"{item['file']}:{item['line']} {item['rule']}")
    return int(bool(findings))


if __name__ == "__main__":
    raise SystemExit(main())
