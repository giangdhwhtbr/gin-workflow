"""Benchmark usage summarizer over a recorded Claude Code transcript."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("summarize_usage", ROOT / "scripts/benchmark/summarize_usage.py")
summarize_usage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(summarize_usage)


class TestSummarizeUsage(unittest.TestCase):
    def test_sums_usage_tool_calls_and_wall_time(self):
        result = summarize_usage.summarize(ROOT / "tests/fixtures/benchmark/session-a.jsonl")
        self.assertEqual({"input_tokens": 130, "output_tokens": 25, "cache_creation_input_tokens": 50,
                          "cache_read_input_tokens": 40, "tool_calls": 1, "wall_seconds": 100.0}, result)

    def test_table_has_one_row_per_label(self):
        table = summarize_usage.table({"gin-easy": ROOT / "tests/fixtures/benchmark/session-a.jsonl"})
        self.assertIn("| gin-easy | 130 | 25 | 50 | 40 | 1 | 100 |", table)

    def test_entries_of_one_message_count_once(self):
        usage = {"input_tokens": 10, "output_tokens": 2, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}
        text = {"type": "text", "text": "a"}
        tool = {"type": "tool_use", "name": "Read", "input": {}}
        entries = [{"type": "assistant", "timestamp": "2026-12-01T00:00:00Z",
                    "message": {"id": "msg_1", "usage": usage, "content": [block]}} for block in (text, tool)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.jsonl"
            path.write_text("\n".join(json.dumps(e) for e in entries), encoding="utf-8")
            result = summarize_usage.summarize(path)
        self.assertEqual((10, 2, 1), (result["input_tokens"], result["output_tokens"], result["tool_calls"]))

    def test_a_line_separator_inside_a_message_does_not_split_the_entry(self):
        entry = {"type": "assistant", "message": {"id": "m", "usage": {"input_tokens": 7}, "content": [{"type": "text", "text": "a\u2028b"}]}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.jsonl"
            path.write_text(json.dumps(entry, ensure_ascii=False) + "\n", encoding="utf-8")
            self.assertEqual(7, summarize_usage.summarize(path)["input_tokens"])
