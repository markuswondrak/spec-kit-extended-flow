"""Tests for the extendedflow workflow function package (xf_model / xf_effort)."""

import importlib.util
import json
import shutil
import tempfile
import unittest
import uuid
from pathlib import Path


PACKAGE = Path(__file__).resolve().parents[1] / "functions" / "extendedflow"


class WorkflowFunctionTests(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary.name)
        installed = self.root / ".specify/workflows/functions/extendedflow"
        shutil.copytree(PACKAGE, installed)
        name = f"xf_test_{uuid.uuid4().hex}"
        spec = importlib.util.spec_from_file_location(name, installed / "__init__.py")
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)

    def tearDown(self):
        self._temporary.cleanup()

    def write(self, relative, document):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(document if isinstance(document, str) else json.dumps(document), encoding="utf-8")

    def test_no_config_leaves_the_agent_default(self):
        self.assertIsNone(self.module.xf_model("plan", {}))
        self.assertIsNone(self.module.xf_effort("plan", {}))

    def test_step_entry_wins_over_default_entry(self):
        self.write("model.config.json", {
            "default": {"model": "base", "reasoning_effort": "low"},
            "plan": {"model": "opus", "reasoning_effort": "high"},
            "tasks": {"model": ""},
        })
        self.assertEqual(self.module.xf_model("plan", {}), "opus")
        self.assertEqual(self.module.xf_effort("plan", {}), "high")
        self.assertEqual(self.module.xf_model("tasks", {}), "base")
        self.assertEqual(self.module.xf_effort("implement", {}), "low")

    def test_run_input_wins_over_every_config_entry(self):
        self.write("model.config.json", {"plan": {"model": "opus", "reasoning_effort": "high"}})
        inputs = {"model": "run-model", "reasoning_effort": "max"}
        self.assertEqual(self.module.xf_model("plan", inputs), "run-model")
        self.assertEqual(self.module.xf_effort("plan", inputs), "max")
        self.assertEqual(self.module.xf_effort("plan", {"reasoning_effort": ""}), "high")

    def test_config_file_precedence(self):
        self.write(".specify/presets/spec-kit-extended-flow/model.config.json", {"default": {"model": "preset"}})
        self.assertEqual(self.module.xf_model("plan", {}), "preset")
        self.write("model.config.json", {"default": {"model": "project"}})
        self.assertEqual(self.module.xf_model("plan", {}), "project")
        self.write("custom/models.json", {"default": {"model": "explicit"}})
        self.assertEqual(self.module.xf_model("plan", {"model_config": "custom/models.json"}), "explicit")

    def test_invalid_config_raises_a_clear_error(self):
        cases = {
            "{not json": "is not valid JSON",
            "[]": "must be a JSON object",
            '{"plan": "opus"}': "entry 'plan' must be an object",
            '{"plan": {"model": 7}}': "entry 'plan'.model must be a string",
            '{"default": {"reasoning_effort": 3}}': "entry 'default'.reasoning_effort must be a string",
        }
        for document, message in cases.items():
            with self.subTest(document=document):
                self.write("model.config.json", document)
                with self.assertRaisesRegex(ValueError, message):
                    self.module.xf_effort("plan", {})

    def test_missing_explicit_config_raises(self):
        with self.assertRaisesRegex(ValueError, "Model config file not found: missing.json"):
            self.module.xf_model("plan", {"model_config": "missing.json"})

    def test_inputs_must_be_the_workflow_inputs_mapping(self):
        with self.assertRaisesRegex(ValueError, "Pass the workflow inputs"):
            self.module.xf_model("plan", "opus")
        with self.assertRaisesRegex(ValueError, "Workflow input 'model' must be a string"):
            self.module.xf_model("plan", {"model": 7})


if __name__ == "__main__":
    unittest.main()
