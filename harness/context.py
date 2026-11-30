"""Build a bounded, reproducible local task packet from an explicit document list."""
import argparse
import hashlib
import sys
from pathlib import Path, PurePosixPath

if __package__:
    from .project import ROOT, load
else:
    from project import ROOT, load


def context_file(root, name):
    path = PurePosixPath(name)
    if ("\\" in name or ":" in name or path.is_absolute() or ".." in path.parts
            or any(p.startswith(".") for p in path.parts)):
        raise ValueError("context paths must be public, repository-relative document paths")
    if name not in {"AGENTS.md", "ARCHITECTURE.md", "README.md"} and (
        not path.parts or path.parts[0] not in {"prompts", "docs"} or path.suffix.lower() != ".md"
    ):
        raise ValueError("only designated Markdown documents may enter a context packet")
    file = root / Path(path)
    if file.resolve() != file or not file.is_file():
        raise ValueError(f"missing or linked document: {name}")
    return file


def packet(root, cfg, task):
    mapping = cfg["context"]
    if task not in mapping["tasks"]:
        raise ValueError("choose a task from: " + ", ".join(mapping["tasks"]))
    parts = [f"# {cfg['project']['name']} / {task}\n"]
    budget = cfg["project"]["context_limit"]
    total = len(parts[0].encode("utf-8"))
    for name in dict.fromkeys(mapping["common"] + mapping["tasks"][task]):
        with context_file(root, name).open("rb") as handle:
            data = handle.read(budget + 1)
        if len(data) > budget:
            raise ValueError(f"context budget exceeded at {name}")
        body = data.decode("utf-8-sig").replace("\r\n", "\n")
        digest = hashlib.sha256(body.encode("utf-8")).hexdigest()[:12]
        part = f"\n## {name} ({digest})\n\n{body.rstrip()}\n"
        total += len(part.encode("utf-8"))
        if total > budget:
            raise ValueError(f"context budget exceeded at {name}")
        parts.append(part)
    return "".join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--task")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        cfg = load()
        if args.check:
            for task in cfg["context"]["tasks"]:
                packet(ROOT, cfg, task)
            print("Context documents verified:", ", ".join(cfg["context"]["tasks"]))
        else:
            sys.stdout.buffer.write(packet(ROOT, cfg, args.task).encode("utf-8"))
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
