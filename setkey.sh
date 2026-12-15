#!/usr/bin/env bash
# 用法：bash setkey.sh '<DeepSeek-Key>' '<群号>'
set -euo pipefail
cd "$(dirname "$0")"
if [ $# -lt 2 ]; then
  echo "用法: bash setkey.sh '<DeepSeek-Key>' '<群号>'" >&2
  exit 2
fi
python3 - "$1" "$2" <<'PY'
import json, sys
p = "config.json"
d = json.load(open(p, encoding="utf-8"))
d["llm"]["api_key"] = sys.argv[1].strip()
d["bot"]["groups"] = [int(x) for x in sys.argv[2].split(",") if x.strip().isdigit()]
open(p, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=2) + "\n")
print("已写入 api_key 与群号:", d["bot"]["groups"])
PY
