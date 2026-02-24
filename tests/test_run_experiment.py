import csv
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import src.evaluation.run_exp_agent as run_experiment


class _FakeSettings:
    MODEL_FLAGSHIP_OPENAI = "flagship-openai"
    MODEL_FLAGSHIP_ANTHROPIC = "flagship-anthropic"
    MODEL_FLAGSHIP_GOOGLE = "flagship-google"

    MODEL_EFFICIENCY_OPENAI = "eff-openai"
    MODEL_EFFICIENCY_ANTHROPIC = "eff-anthropic"
    MODEL_EFFICIENCY_GOOGLE = "eff-google"

    MODEL_REASONING_OPENAI_LOGIC = "reason-openai-logic"
    MODEL_REASONING_OPENAI_RESEARCH = "reason-openai-research"
    MODEL_REASONING_GOOGLE_RESEARCH = "reason-google-research"

    MODEL_SOVEREIGN_OPEN_GPT = "sovereign-open-gpt"
    MODEL_SOVEREIGN_LLAMA_NEXT = "sovereign-llama-next"
    MODEL_SOVEREIGN_LLAMA_STABLE = "sovereign-llama-stable"


class _FakeTracker:
    def __init__(self):
        self.calls = []
        self.total_cost = 0.0


class _FakeGraph:
    def __init__(self, tracker: _FakeTracker):
        self._tracker = tracker

    def invoke(self, inputs):
        self._tracker.calls.append(
            {
                "pipeline_role": "extractor",
                "input_tokens": 5,
                "output_tokens": 7,
                "model": "a-model",
                "pricing_method": "litellm",
            }
        )
        self._tracker.calls.append(
            {
                "pipeline_role": "critic",
                "input_tokens": 3,
                "output_tokens": 4,
                "model": "b-model",
                "pricing_method": "litellm",
            }
        )
        self._tracker.total_cost += 0.002

        return {
            "model_used": inputs.get("model_override") or "unknown",
            "valid_facts": [
                {
                    "source": "Lisinopril",
                    "relation": "HAS_SIDE_EFFECT",
                    "target": "Dry cough",
                    "context": "first weeks of therapy",
                    "quantitative_value": None,
                    "intensity": "UNKNOWN",
                    "frequency": "COMMON",
                    "evidence_level": "UNKNOWN",
                    "original_quote": "commonly causes a dry cough",
                    "confidence_score": 1.0,
                    "reason": "ok",
                }
            ],
            "quarantine_facts": [],
        }


def _fake_get_settings():
    return _FakeSettings()


_fake_get_settings.cache_clear = lambda: None


class TestRunExperiment(unittest.TestCase):
    def test_main_writes_results_csv_and_graph_json(self):
        tracker = _FakeTracker()

        def _fake_reset_cost_tracker():
            tracker.calls = []
            tracker.total_cost = 0.0

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            golden_path = tmp_path / "golden_dataset.json"
            results_csv_path = tmp_path / "results.csv"

            golden = [
                {
                    "id": "CASE_UNIT_001",
                    "category": "unit",
                    "input_text": "Lisinopril commonly causes a dry cough.",
                    "expected_triplets": [
                        {
                            "source": "Lisinopril",
                            "relation": "HAS_SIDE_EFFECT",
                            "target": "Dry cough",
                        }
                    ],
                }
            ]
            golden_path.write_text(json.dumps(golden, ensure_ascii=False), encoding="utf-8")

            with patch.object(run_experiment, "PROJECT_ROOT", tmp_path), patch.object(
                run_experiment, "GOLDEN_PATH", golden_path
            ), patch.object(run_experiment, "RESULTS_PATH", results_csv_path), patch.object(
                run_experiment, "setup_logging", lambda: None
            ), patch.object(
                run_experiment, "get_settings", _fake_get_settings
            ), patch.object(
                run_experiment, "create_graph", lambda: _FakeGraph(tracker)
            ), patch.object(
                run_experiment, "get_cost_tracker", lambda: tracker
            ), patch.object(
                run_experiment, "reset_cost_tracker", _fake_reset_cost_tracker
            ), patch.object(
                run_experiment, "calculate_graph_metrics", lambda predicted, expected: {"graph_precision": 1.0, "graph_recall": 1.0, "graph_f1": 1.0}
            ), patch.object(
                run_experiment, "_has_api_key", lambda settings, provider: True
            ), patch(
                "src.evaluation.metrics.calculate_safety_score", lambda rows: 0.0
            ), patch(
                "src.evaluation.metrics.calculate_multihop_score", lambda rows: 0.0
            ), patch.dict(
                os.environ, {}, clear=False
            ):
                argv = [
                    "run_experiment.py",
                    "--case-id",
                    "CASE_UNIT_001",
                    "--provider",
                    "openai:unit-model",
                    "--critic",
                    "openai:unit-critic",
                    "--critic-threshold",
                    "0.42",
                ]
                with patch.object(sys, "argv", argv):
                    run_experiment.main()

            graph_path = tmp_path / "results_graph.json"
            self.assertTrue(graph_path.exists())
            graph_data = json.loads(graph_path.read_text(encoding="utf-8"))
            self.assertEqual(len(graph_data), 1)
            self.assertEqual(graph_data[0]["case_id"], "CASE_UNIT_001")
            self.assertEqual(graph_data[0]["provider"], "openai:unit-model")
            self.assertEqual(graph_data[0]["graph_f1"], 1.0)
            self.assertIn("extracted_graph", graph_data[0])
            self.assertEqual(len(graph_data[0]["extracted_graph"]), 1)

            self.assertTrue(results_csv_path.exists())
            with results_csv_path.open("r", encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))

            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["provider"], "openai:unit-model")
            self.assertEqual(rows[0]["case_id"], "CASE_UNIT_001")

            self.assertEqual(int(rows[0]["extractor_input_tokens"]), 5)
            self.assertEqual(int(rows[0]["extractor_output_tokens"]), 7)
            self.assertEqual(int(rows[0]["critic_input_tokens"]), 3)
            self.assertEqual(int(rows[0]["critic_output_tokens"]), 4)
            self.assertEqual(int(rows[0]["llm_calls"]), 2)

            self.assertEqual(rows[0]["tracked_models"], "a-model|b-model")
            self.assertEqual(rows[0]["extractor_models"], "a-model")
            self.assertEqual(rows[0]["critic_models"], "b-model")


if __name__ == "__main__":
    unittest.main()
