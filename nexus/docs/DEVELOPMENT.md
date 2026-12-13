# Development
    python3 -m venv .venv && source .venv/bin/activate
    pip install -e ".[dev]"
    ruff format . && ruff check . && mypy && pytest --cov=nexus
    python scripts/benchmark.py
    pip wheel . --no-deps -w dist

Rules: engines never import the CLI; never delete or overwrite user data without
confirmation; schema changes are new entries at the end of MIGRATIONS; tests use
temporary folders and NEXUS_HOME. Add a test with every change.
