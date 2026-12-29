#!/bin/zsh
set -eu
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
py=python3
if [[ -x .venv/bin/python ]]; then
  py="$PWD/.venv/bin/python"
elif [[ -x "$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3" ]] &&
     ! python3 -m model.check_env --python-only >/dev/null 2>&1; then
  py="$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3"
fi
if ! "$py" -m model.check_env --launch; then
  echo "首次使用请按 创作中心.md 准备依赖。"
  exit 1
fi
echo '本地试排模式，不调用写作或绘图 API。终端保持打开即可使用。'
exec "$py" -m model.center --offline
