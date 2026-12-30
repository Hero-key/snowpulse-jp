import json
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

JST = timezone(timedelta(hours=9))
now_str = datetime.now(JST).strftime("%Y-%m-%d %H:%M JST")

# 全46スキー場のID・緯度・経度・山頂標高（index.htmlと同一）
RESORTS = [
    ("happo", 36.697, 137.840, 1830),
    ("cortina", 36.774, 137.890, 1402),
    ("tsugaike", 36.758, 137.868, 1704),
    ("iwatake", 36.721, 137.855, 1289),
    ("goryu", 36.663, 137.835, 1676),
    ("hakuba47", 36.678, 137.832, 1614),
    ("norikura", 36.770, 137.878, 1300),
    ("sanokasa", 36.625, 137.837, 1200),
    ("kashimayari", 36.602, 137.826, 1550),
    ("jiigatake", 36.561, 137.810, 1230),
    ("kagura", 36.879, 138.758, 1845),
    ("naeba", 36.794, 138.782, 1789),
    ("gala", 36.950, 138.795, 1181),
    ("joetsu", 37.007, 138.828, 1017),
    ("ishiuchi", 36.968, 138.803, 920),
    ("kandatsu", 36.912, 138.801, 1000),
    ("yuzawakogen", 36.935, 138.802, 1170),
    ("nakazato", 36.916, 138.842, 702),
    ("iwappara", 36.930, 138.828, 985),
    ("maiko", 37.018, 138.868, 920),
    ("seki", 36.890, 138.174, 1230),
    ("akakan", 36.885, 138.163, 1500),
    ("akakura", 36.896, 138.176, 1210),
    ("nozawa", 36.924, 138.452, 1650),
    ("suginohara", 36.854, 138.169, 1855),
    ("madarao", 36.852, 138.366, 1350),
    ("ikenotaira", 36.872, 138.169, 1500),
    ("tangram", 36.842, 138.348, 1320),
    ("shiga", 36.709, 138.504, 2307),
    ("sugadaira", 36.533, 138.352, 1650),
    ("karuizawa", 36.337, 138.637, 1155),
    ("marunuma", 36.817, 139.349, 2000),
    ("kawaba", 36.737, 139.118, 1870),
    ("kusatsu", 36.628, 138.587, 1610),
    ("tanbara", 36.774, 139.064, 1550),
    ("hunter", 36.938, 139.726, 1638),
    ("palcall", 36.502, 138.510, 2100),
    ("zao", 38.163, 140.405, 1661),
    ("nekoma", 37.603, 140.008, 1590),
    ("inawashiro", 37.584, 140.123, 1255),
    ("grandeco", 37.705, 140.116, 1590),
    ("geto", 39.217, 140.869, 1070),
    ("appi", 40.002, 140.966, 1328),
    ("niseko", 42.863, 140.699, 1200),
    ("rusutsu", 42.748, 140.896, 994),
    ("furano", 43.324, 142.362, 1074),
]

def fetch_batch(batch):
    lats = ",".join(str(r[1]) for r in batch)
    lons = ",".join(str(r[2]) for r in batch)
    elevs = ",".join(str(r[3]) for r in batch)
    url = (
        f"https://api.open-meteo.com/v1/forecast"
        f"?latitude={lats}&longitude={lons}&elevation={elevs}"
        f"&hourly=snow_depth&daily=snowfall_sum"
        f"&past_days=1&forecast_days=1&timezone=Asia%2FTokyo"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "SnowPulseJP/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data if isinstance(data, list) else [data]

out_path = Path("data/snow.json")
out_path.parent.mkdir(parents=True, exist_ok=True)

existing = {}
if out_path.exists():
    try:
        existing = json.loads(out_path.read_text(encoding="utf-8"))
    except Exception:
        existing = {}

resorts_data = existing.get("resorts", {})
ok = 0

for i in range(0, len(RESORTS), 10):
    batch = RESORTS[i:i+10]
    try:
        results = fetch_batch(batch)
        for (rid, _, _, _), item in zip(batch, results):
            depths = [d for d in item.get("hourly", {}).get("snow_depth", []) if d is not None]
            snow_cm = round(depths[-1] * 100) if depths else None

            snowfalls = [s for s in item.get("daily", {}).get("snowfall_sum", []) if s is not None]
            diff_cm = round(snowfalls[0]) if snowfalls else 0

            entry = resorts_data.get(rid, {})
            if snow_cm is not None and snow_cm >= 0:
                entry["snow"] = snow_cm
            entry["diff"] = max(0, diff_cm)
            resorts_data[rid] = entry
            ok += 1
    except Exception as e:
        print(f"Batch {i} failed: {e}")

payload = {
    "updated_at": now_str,
    "source": "Open-Meteo (snow_depth / snowfall_sum)",
    "resorts": resorts_data,
}

out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Updated {ok}/{len(RESORTS)} resorts at {now_str}")
