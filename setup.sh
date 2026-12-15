#!/usr/bin/env bash
# 一键：系统依赖 → Python 依赖 → NapCat → 配置 → systemd
# 用法：cd /opt/qq-bot && bash setup.sh
set -euo pipefail
cd "$(dirname "$0")"

echo "===== 1/4 系统依赖 ====="
if command -v dnf >/dev/null 2>&1; then
  dnf install -y python3 python3-pip curl openssl
elif command -v apt-get >/dev/null 2>&1; then
  apt-get update && apt-get install -y python3 python3-venv python3-pip curl openssl
else
  echo "未知发行版" >&2; exit 1
fi

echo "===== 2/4 Python 依赖（清华源） ====="
python3 -m venv .venv
. .venv/bin/activate
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt

echo "===== 3/4 安装 NapCat（官方一键，Shell 版非 Docker） ====="
if ! command -v napcat >/dev/null 2>&1; then
  curl -fsSL -o napcat.sh https://nclatest.znin.net/NapNeko/NapCat-Installer/main/script/install.sh
  # 非交互：Shell 安装 + 装 cli + 不用代理
  bash napcat.sh --docker n --cli y --proxy 0 || {
    echo "自动安装未成功，请手动执行：bash napcat.sh --tui"
  }
else
  echo "NapCat 已存在，跳过"
fi

echo "===== 4/4 配置与 systemd ====="
[ -f config.json ] || cp config.example.json config.json
TOKEN=$(openssl rand -hex 16)
python3 - "$TOKEN" <<'PY'
import json, sys
p = "config.json"
d = json.load(open(p, encoding="utf-8"))
d["onebot"]["access_token"] = sys.argv[1]
open(p, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=2) + "\n")
print("OneBot WS Token:", sys.argv[1])
PY

if [ "$(id -u)" = "0" ]; then
  cat > /etc/systemd/system/qqbot.service <<EOF
[Unit]
Description=quanye-yeren QQ bot
After=network-online.target
Wants=network-online.target
[Service]
Type=simple
User=root
WorkingDirectory=$PWD
ExecStart=$PWD/.venv/bin/python -m bot.main
Restart=always
RestartSec=5
[Install]
WantedBy=multi-user.target
EOF
  systemctl daemon-reload
fi

echo "===== 安装完成 ====="
echo "OneBot WS Token 见上方输出（填到 NapCat WebUI 的 WebSocket 服务器）"
echo "下一步：启动 NapCat → 小号扫码 → WebUI 建 WS 服务器 127.0.0.1:3001 → bash setkey.sh '<Key>' '<群号>' → systemctl enable --now qqbot"
