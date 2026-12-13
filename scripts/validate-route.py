#!/usr/bin/env python3
"""Validate router inputs and load optional project context for routing.

Reads ``flow`` and ``confidence_threshold`` from the run's ``inputs.json`` file
rather than from a shell ``run:`` line so user input is never interpreted as
shell syntax. Emits a JSON object on stdout for the router workflow's
``validate-route`` step.
"""

import json
import math
import os
import re
import stat
import sys
from pathlib import Path


RUNS_DIR = Path(".specify") / "workflows" / "runs"
RUN_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")
VALID_FLOWS = ("", "feature", "bugfix", "quick")
DEFAULT_CONFIDENCE_THRESHOLD = "0.8"
MAX_CONTEXT_BYTES = 16 * 1024

CONTEXT_FILES = (
    ("architecture_overview", Path("docs") / "architecture" / "overview.md"),
    ("constraints", Path("AGENTS.md")),
)


def error(message: str) -> int:
    print(f"ERROR: {message}", file=sys.stderr)
    return 1


class InputError(Exception):
    """Raised when the workflow run inputs are missing or invalid."""


def load_run_inputs(run_id: str) -> dict:
    if not RUN_ID_PATTERN.fullmatch(run_id):
        raise InputError(f"Invalid run id: {run_id!r}.")
    inputs_path = RUNS_DIR / run_id / "inputs.json"
    try:
        document = json.loads(inputs_path.read_text(encoding="utf-8"))
    except OSError:
        raise InputError(f"Workflow inputs not found: {inputs_path}")
    except json.JSONDecodeError:
        raise InputError(f"Workflow inputs are not valid JSON: {inputs_path}")
    if not isinstance(document, dict) or not isinstance(document.get("inputs"), dict):
        raise InputError(f"Workflow inputs are malformed: {inputs_path}")
    return document["inputs"]


def read_input(inputs: dict, key: str, default: str = "") -> str:
    value = inputs.get(key, default)
    if value is None:
        return default
    if not isinstance(value, str):
        raise InputError(f"Workflow input {key!r} must be a string.")
    return value


def validate_flow(value: str) -> str:
    if value not in VALID_FLOWS:
        allowed = ", ".join(repr(item) for item in VALID_FLOWS)
        raise InputError(f"Invalid flow {value!r}. Expected one of: {allowed}.")
    return value


def validate_confidence_threshold(value: str) -> float:
    raw = value.strip() if value.strip() else DEFAULT_CONFIDENCE_THRESHOLD
    try:
        threshold = float(raw)
    except ValueError:
        raise InputError(
            f"Invalid confidence_threshold {value!r}. Expected a number between 0.0 and 1.0."
        )
    if not math.isfinite(threshold) or threshold < 0.0 or threshold > 1.0:
        raise InputError(
            f"Invalid confidence_threshold {value!r}. Expected a number between 0.0 and 1.0."
        )
    return 0.0 if threshold == 0.0 else threshold


def read_optional_context(relative_path: Path) -> str:
    """Safely read an optional context file relative to cwd.

    Skips missing files, symlinks, non-regular files, and paths that resolve
    outside the current working directory. Invalid UTF-8 bytes are replaced and
    oversized files are truncated with a warning on stderr.
    """
    cwd = Path.cwd().resolve()
    current = cwd
    for part in relative_path.parts:
        current = current / part
        if current.is_symlink():
            return ""
    try:
        resolved = current.resolve(strict=False)
    except OSError:
        return ""
    if not resolved.is_relative_to(cwd):
        return ""

    try:
        file_stat = os.lstat(resolved)
    except OSError:
        return ""
    if not stat.S_ISREG(file_stat.st_mode):
        return ""

    try:
        with resolved.open("rb") as handle:
            raw = handle.read(MAX_CONTEXT_BYTES + 1)
    except OSError:
        return ""

    if len(raw) > MAX_CONTEXT_BYTES:
        print(
            f"WARNING: Truncating {relative_path.as_posix()} to {MAX_CONTEXT_BYTES} bytes for routing context.",
            file=sys.stderr,
        )
        raw = raw[:MAX_CONTEXT_BYTES]

    return raw.decode("utf-8", errors="replace")


def main() -> int:
    run_id = sys.argv[1] if len(sys.argv) > 1 else ""
    if not run_id:
        return error("Run id is required.")

    try:
        inputs = load_run_inputs(run_id)
        flow = validate_flow(read_input(inputs, "flow"))
        confidence_threshold = validate_confidence_threshold(
            read_input(inputs, "confidence_threshold", DEFAULT_CONFIDENCE_THRESHOLD)
        )
    except InputError as exc:
        return error(str(exc))

    payload = {
        "flow": flow,
        "confidence_threshold": confidence_threshold,
    }
    for key, rel_path in CONTEXT_FILES:
        payload[key] = read_optional_context(rel_path)

    sys.stdout.write(json.dumps(payload))
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except BrokenPipeError:
        raise SystemExit(1)
    except Exception as exc:
        print(f"ERROR: Unexpected error: {exc}", file=sys.stderr)
        raise SystemExit(1)
