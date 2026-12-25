# Tests

## Purpose

Checks of the skills, and tests of the commands and helpers they contain.

## Contents

- `check_skills.py` — checks metadata, links and the README table, compiles Python examples
  and checks shell syntax with `bash -n` or `sh -n`, without running any example
- `test_node_prepare.py` — runs the operator examples through the real CLI parsers, without
  starting anything
- `test_node_status.py` — the node status helper, with simulated RPC responses
- `test_bds_example.py` — the freshness guard, against healthy, stale and unverified indexes

## Notes

Run both from the repo root:

```bash
uv run --script tests/check_skills.py
python3 -m unittest discover -s tests
```

- `check_skills.py` declares its YAML and Markdown parsers itself.
- The operator examples need sibling checkouts of `xian-cli` and `xian-contracting`. Outside
  that layout, set `XIAN_WORKSPACE` to their parent directory to require the check.
