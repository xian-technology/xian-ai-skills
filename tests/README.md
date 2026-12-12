# Skill and helper tests

Run `uv run --script tests/check_skills.py` for the standalone package checks.
The script declares its YAML and Markdown parsers inline. It compiles Python
examples and checks shell syntax with `bash -n` or `sh -n` without executing
the examples.

Run `python3 -m unittest discover -s tests` from the repository root.

The validator-key file tests use dummy JSON, temporary directories and explicit
POSIX modes. They check private permissions, forced overwrites, symlink refusal
and preflight handling when an output file already exists. They do not generate
or print private signing keys.
