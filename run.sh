#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if [[ -x .venv/bin/streamlit ]]; then
  exec .venv/bin/streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false "$@"
fi
exec uv run --locked streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false "$@"
