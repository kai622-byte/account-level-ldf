#!/bin/bash
cd "$(dirname "$0")" || exit 1
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

if ! command -v uv >/dev/null 2>&1 && command -v brew >/dev/null 2>&1; then
    echo "First run: installing uv, the tool that sets up Python for the calculator."
    brew install uv
fi
if ! command -v uv >/dev/null 2>&1; then
    echo "uv is not installed. Install it from https://docs.astral.sh/uv/ or ask IT, then run this again."
    read -r -p "Press Return to close."
    exit 1
fi

if [ ! -f "$HOME/.streamlit/credentials.toml" ]; then
    mkdir -p "$HOME/.streamlit"
    printf '[general]\nemail = ""\n' > "$HOME/.streamlit/credentials.toml"
fi

echo "Starting the calculator. The first run downloads Python and its libraries and can take a few minutes."
echo "The calculator opens in your browser. Close this window to stop it."
uv run --no-dev streamlit run src/ldf/features/calculator/app.py --server.address localhost --browser.gatherUsageStats false \
    || read -r -p "Press Return to close."
