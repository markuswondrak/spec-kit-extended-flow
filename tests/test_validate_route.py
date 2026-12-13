"""Isolated black-box tests for scripts/validate-route.py."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "validate-route.py"


class ValidateRouteTests(unittest.TestCase):
    def run_validate(self, cwd: Path, run_id: str, inputs: dict | None = None):
        if inputs is not None:
            run_dir = cwd / ".specify" / "workflows" / "runs" / run_id
            run_dir.mkdir(parents=True, exist_ok=True)
            (run_dir / "inputs.json").write_text(
                json.dumps({"inputs": inputs}), encoding="utf-8"
            )
        return subprocess.run(
            [sys.executable, str(SCRIPT), run_id],
            cwd=cwd,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )

    def test_defaults_and_missing_context_files_succeed(self):
        with tempfile.TemporaryDirectory() as tmp:
            cwd = Path(tmp)
            result = self.run_validate(cwd, "run-1", {})
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual(
            json.loads(result.stdout),
            {
                "flow": "",
                "confidence_threshold": 0.8,
                "architecture_overview": "",
                "constraints": "",
            },
        )

    def test_valid_explicit_flows_are_accepted(self):
        for flow in ("", "feature", "bugfix", "quick"):
            with self.subTest(flow=flow), tempfile.TemporaryDirectory() as tmp:
                result = self.run_validate(Path(tmp), "run-1", {"flow": flow})
                self.assertEqual((result.returncode, result.stderr), (0, ""))
                self.assertEqual(json.loads(result.stdout)["flow"], flow)

    def test_invalid_flow_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_validate(Path(tmp), "run-1", {"flow": "deploy"})
        self.assertEqual(result.returncode, 1)
        self.assertIn("ERROR:", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_valid_confidence_thresholds_are_accepted(self):
        for raw, expected in (("0", 0.0), ("0.0", 0.0), ("0.65", 0.65), ("1", 1.0), ("1.0", 1.0), ("", 0.8)):
            with self.subTest(raw=raw), tempfile.TemporaryDirectory() as tmp:
                result = self.run_validate(
                    Path(tmp), "run-1", {"confidence_threshold": raw}
                )
                self.assertEqual((result.returncode, result.stderr), (0, ""))
                self.assertEqual(json.loads(result.stdout)["confidence_threshold"], expected)

    def test_invalid_confidence_thresholds_exit_nonzero(self):
        for raw in ("-0.1", "1.1", "nan", "inf", "high"):
            with self.subTest(raw=raw), tempfile.TemporaryDirectory() as tmp:
                result = self.run_validate(
                    Path(tmp), "run-1", {"confidence_threshold": raw}
                )
                self.assertEqual(result.returncode, 1)
                self.assertIn("ERROR:", result.stderr)
                self.assertEqual(result.stdout, "")

    def test_invalid_run_id_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_validate(Path(tmp), "../escape")
        self.assertEqual(result.returncode, 1)
        self.assertIn("ERROR:", result.stderr)

    def test_loads_present_context_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            cwd = Path(tmp)
            overview = cwd / "docs" / "architecture" / "overview.md"
            overview.parent.mkdir(parents=True)
            overview.write_text("# Overview\nLayered service.\n", encoding="utf-8")
            (cwd / "AGENTS.md").write_text("# Constraints\nNo guessing.\n", encoding="utf-8")
            result = self.run_validate(cwd, "run-1", {})
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        data = json.loads(result.stdout)
        self.assertEqual(data["architecture_overview"], "# Overview\nLayered service.\n")
        self.assertEqual(data["constraints"], "# Constraints\nNo guessing.\n")

    def test_skips_symlinked_context_files_and_parent_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outside = root / "outside.md"
            outside.write_text("SECRET", encoding="utf-8")
            outside_dir = root / "outside_dir"
            outside_dir.mkdir()
            (outside_dir / "overview.md").write_text("SECRET", encoding="utf-8")

            cwd = root / "project"
            cwd.mkdir()
            (cwd / "AGENTS.md").symlink_to(outside)
            (cwd / "docs").mkdir()
            (cwd / "docs" / "architecture").symlink_to(outside_dir)

            result = self.run_validate(cwd, "run-1", {})
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        data = json.loads(result.stdout)
        self.assertEqual(data["architecture_overview"], "")
        self.assertEqual(data["constraints"], "")

    def test_handles_non_utf8_and_truncates_oversized_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            cwd = Path(tmp)
            (cwd / "AGENTS.md").write_bytes(b"\xff\xfe" + b"a" * (16 * 1024 + 50))
            result = self.run_validate(cwd, "run-1", {})
        self.assertEqual(result.returncode, 0)
        self.assertIn("WARNING:", result.stderr)
        data = json.loads(result.stdout)
        self.assertIn("\ufffd", data["constraints"])
        self.assertLessEqual(len(data["constraints"]), 16 * 1024)
