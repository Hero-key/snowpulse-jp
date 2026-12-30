import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

JST = timezone(timedelta(hours=9))
now_str = datetime.now(JST).strftime("%Y-%m-%d %H:%M JST")

out_path = Path("data/snow.json")
out_path.parent.mkdir(parents=True, exist_ok=True)

# 既存データがあれば読み込み、更新日時だけ新しくする（土台）
data = {}
if out_path.exists():
    try:
        data = json.loads(out_path.read_text(encoding="utf-8"))
    except Exception:
        data = {}

data["updated_at"] = now_str
# 今後ここに各スキー場のスクレイピング処理を追加できます
# 例: data["resorts"] = { "happo": {"snow": 155, "diff": 60, "liftRate": 82}, ... }

out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Updated data/snow.json at {now_str}")
