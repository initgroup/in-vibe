"""Create a standalone starter, copying only the explicitly published files."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "AGENTS.md", "ARCHITECTURE.md", "project.toml", "pyproject.toml", ".gitignore", ".gitattributes",
    ".codex/hooks.json", ".githooks/pre-commit", ".github/workflows/ci.yml", ".github/pull_request_template.md",
    ".vscode/tasks.json", ".vscode/launch.json", ".vscode/settings.json", ".vscode/extensions.json",
    "harness/__init__.py", "harness/project.py", "harness/context.py", "harness/validate.py",
    "harness/controller.py", "harness/review.schema.json", "tests/test_controller.py",
    "harness/run_tests.py", "harness/codex_stop.py",
    "prompts/plan.md", "prompts/fix.md", "prompts/review.md",
    "docs/STARTER.md", "docs/CONTRACT.md", "docs/DECISIONS.md", "docs/WORKFLOW.md", "docs/HANDOFF.md", "docs/OPERATIONS.md",
    "src/__init__.py", "src/lines.py", "scripts/smoke.py", "tests/__init__.py", "tests/cases.json",
    "tests/test_acceptance.py", "tests/test_harness.py",
)


def create(source, target):
    target = target.resolve()
    if target.is_relative_to(source):
        raise ValueError("choose a new directory outside the source repository")
    mapping = [(source / name, target / name) for name in FILES]
    mapping.append((source / "docs/STARTER.md", target / "README.md"))
    for src, _ in mapping:
        if src.resolve() != src or not src.is_file():
            raise ValueError("missing or linked template file: " + str(src.relative_to(source)))
    target.mkdir(exist_ok=False)
    created = []
    dirs = {target}
    try:
        for src, dest in mapping:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dirs.update(parent for parent in dest.parents if parent.is_relative_to(target))
            with dest.open("xb") as file:
                created.append(dest)
                if dest == target / "README.md":
                    doc = src.read_text(encoding="utf-8")
                    for name in ("CONTRACT", "HANDOFF", "WORKFLOW", "OPERATIONS", "DECISIONS"):
                        doc = doc.replace(f"]({name}.md)", f"](docs/{name}.md)")
                    file.write(doc.encode("utf-8"))
                else:
                    file.write(src.read_bytes())
            if dest.name == "pre-commit":
                dest.chmod(0o755)
    except OSError:
        for dest in reversed(created):
            dest.unlink(missing_ok=True)
        for directory in sorted(dirs, key=lambda path: len(path.parts), reverse=True):
            try:
                directory.rmdir()
            except OSError:
                pass
        raise
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="new folder in an existing parent directory")
    args = parser.parse_args()
    try:
        print(create(ROOT, args.destination))
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
