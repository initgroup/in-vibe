"""Load the repository's reviewed context map and check definitions."""
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")


def names(table, label):
    if not isinstance(table, dict) or not table or not all(NAME.fullmatch(k) for k in table):
        raise ValueError(f"{label}: expected a nonempty table of named entries")
    return table


def strings(items, label):
    if not isinstance(items, list) or not items or not all(isinstance(s, str) and s.strip() for s in items):
        raise ValueError(f"{label}: expected a nonempty string array")
    return items


def load(root=ROOT):
    with (root / "project.toml").open("rb") as handle:
        cfg = tomllib.load(handle)
    project = cfg.get("project", {})
    if not isinstance(project, dict) or not isinstance(project.get("name"), str) or not project["name"].strip():
        raise ValueError("project.name is required")
    budget = project.get("context_limit")
    if type(budget) is not int or not 1 <= budget <= 250000:
        raise ValueError("project.context_limit must be 1..250000 bytes")
    context = cfg.get("context")
    if not isinstance(context, dict):
        raise ValueError("context table is required")
    strings(context.get("common"), "context.common")
    for task, files in names(context.get("tasks"), "context.tasks").items():
        strings(files, task)
    checks = names(cfg.get("checks"), "checks")
    for name, check in checks.items():
        if not isinstance(check, dict):
            raise ValueError(f"{name}: invalid check")
        strings(check.get("argv"), name)
        if type(check.get("timeout")) is not int or not 1 <= check["timeout"] <= 600:
            raise ValueError(f"{name}: timeout must be 1..600 seconds")
        blocked = check.get("blocked_codes", [])
        if not isinstance(blocked, list) or not all(type(n) is int and 1 <= n <= 255 for n in blocked):
            raise ValueError(f"{name}: invalid blocked_codes")
    profiles = names(cfg.get("profiles"), "profiles")
    if "default" not in profiles:
        raise ValueError("profiles.default is required")
    for name, ids in profiles.items():
        if not set(strings(ids, name)) <= checks.keys() or len(ids) != len(set(ids)):
            raise ValueError(f"{name}: unknown or duplicate check")
    return cfg
