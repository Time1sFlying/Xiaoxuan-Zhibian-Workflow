#!/bin/zsh
set -eu
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v node >/dev/null || ! python3 -c 'import docx,PIL' >/dev/null 2>&1; then
  echo "请先安装 Node.js、Python 3、python-docx 和 Pillow，参见 创作中心.md。"
  exit 1
fi
echo '本地试排模式，不调用写作或绘图 API。终端保持打开即可使用。'
exec python3 -m model.center --offline
