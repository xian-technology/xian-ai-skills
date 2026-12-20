"""Run the documented freshness gate without a database or network."""

import unittest
from pathlib import Path
from types import SimpleNamespace


class IndexReadiness(unittest.TestCase):
    def test_freshness_requires_a_verified_tip(self):
        guide = Path(__file__).parents[1] / "xian-bds-skill/SKILL.md"
        example = next(
            block.split("```", 1)[0]
            for block in guide.read_text().split("```python\n")[1:]
            if block.startswith("def require_current_index(")
        )
        scope = {}
        exec(compile(example, str(guide), "exec"), scope)
        ready = scope["require_current_index"]
        fields = dict(
            worker_running=True,
            index_ready=True,
            db_status="ok",
            alerts=[],
            indexed_height=42,
            current_block_height=42,
            height_lag=0,
        )
        ready(SimpleNamespace(**fields), 42)
        for changes in (
            {"worker_running": False},
            {"index_ready": False},
            {"index_ready": None},
            {"db_status": "error"},
            {"alerts": [{"level": "warning"}]},
            {"indexed_height": 43},
            {"height_lag": 1},
            {"current_block_height": None},
            {"indexed_height": None},
            {"indexed_height": 41, "current_block_height": 41},
        ):
            with self.subTest(changes=changes), self.assertRaises(RuntimeError):
                ready(SimpleNamespace(**(fields | changes)), 42)
