#!/bin/zsh
set -eu
cd "${0:A:h}"
export PATH="/Library/Frameworks/Python.framework/Versions/3.12/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if [[ -x .venv/bin/python ]]; then
    .venv/bin/python -m model.demo
else
    python3 -m model.demo
fi
