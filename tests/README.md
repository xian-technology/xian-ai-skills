# Skill and helper tests

Run `uv run --script tests/check_skills.py` for the standalone package checks.
The script declares its YAML and Markdown parsers inline. It compiles Python
examples and checks shell syntax with `bash -n` or `sh -n` without executing
the examples.

Run `python3 -m unittest discover -s tests` from the repository root.

The node status tests use simulated RPC responses. The preparation example
runs through the CLI parser using sibling `xian-cli` and `xian-contracting`
checkouts. Set `XIAN_WORKSPACE` to their parent directory to require this
check when working outside the sibling layout.
