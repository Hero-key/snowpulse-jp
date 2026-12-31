import json
import re
import time
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

import requests
from bs4 import BeautifulSoup

JST = timezone(timedelta(hours=9))
now_str = datetime.now(JST).strftime("%Y-%m-%d %H:%M JST")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
}

# 全46スキー場のID・緯度・経度・山頂標高（Open-Meteoフォールバック用）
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

# SURF&SNOW の各スキー場URL（必要に応じて残りの場も追記できます）
PORTAL_URLS = {
    "happo": "https://surfsnow.jp/guide/htm/r0021s.htm",
    "cortina": "https://surfsnow.jp/guide/htm/r0033s.htm",
    "tsugaike": "https://surfsnow.jp/guide/htm/r0022s.htm",
    "iwatake": "https://surfsnow.jp/guide/htm/r0024s.htm",
    "goryu": "https://surfsnow.jp/guide/htm/r0023s.htm",
    "hakuba47": "https://surfsnow.jp/guide/htm/r0025s.htm",
    "kagura": "https://surfsnow.jp/guide/htm/r0074s.htm",
    "naeba": "https://surfsnow.jp/guide/htm/r0075s.htm",
    "gala": "https://surfsnow.jp/guide/htm/r0077s.htm",
    "nozawa": "https://surfsnow.jp/guide/htm/r0015s.htm",
    "shiga": "https://surfsnow.jp/guide/htm/r0019s.htm",
    "marunuma": "https://surfsnow.jp/guide/htm/r0063s.htm",
    "kawaba": "https://surfsnow.jp/guide/htm/r0064s.htm",
    "zao": "https://surfsnow.jp/guide/htm/r0128s.htm",
    "niseko": "https://surfsnow.jp/guide/htm/r0232s.htm",
}


def fetch_open_meteo_batch(batch):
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

def parse_portal(url):
    """ポータルページから積雪・リフト稼働率・滑走可否を抽出"""
    resp = requests.get(url, headers=HEADERS, timeout=15)
    if resp.status_code != 200:
        return None
    soup = BeautifulSoup(resp.text, "html.parser")
    text = soup.get_text(" ", strip=True)
    out = {}

    # 積雪量（例: 積雪 150cm）
    m_snow = re.search(r"積雪[^\d]{0,10}(\d{1,3})\s*cm", text)
    if m_snow:
        out["snow"] = int(m_snow.group(1))

    # 滑走可否（誤検出を防ぐため、滑走可系を先に判定）
    for status in ("全面滑走可", "全面可", "一部滑走可", "一部可", "滑走可", "準備中"):
        if status in text:
            out["status"] = status
            break
    if "status" not in out and out.get("snow", 0) == 0 and "クローズ" in text:
        out["status"] = "クローズ"

    # リフト運行数（例: リフト 8 / 10、運行 8本 / 全10本 等）
    m_lift = re.search(r"リフト[^\d]{0,15}(\d{1,2})\s*(?:基|本)?\s*/\s*(?:全)?(\d{1,2})\s*(?:基|本)?", text)
    if not m_lift:
        m_lift = re.search(r"(\d{1,2})\s*/\s*(\d{1,2})\s*(?:基|本)", text)
    if m_lift:
        running, total = int(m_lift.group(1)), int(m_lift.group(2))
        if 0 < total <= 60 and running <= total:
            out["liftRate"] = round((running / total) * 100)
            out["liftText"] = f"{running}/{total}基"

    return out if out else None

out_path = Path("data/snow.json")
out_path.parent.mkdir(parents=True, exist_ok=True)

existing = {}
if out_path.exists():
    try:
        existing = json.loads(out_path.read_text(encoding="utf-8"))
    except Exception:
        existing = {}

resorts_data = existing.get("resorts", {})
ok_meteo = 0
ok_portal = 0

# 1. Open-Meteo で全46場の積雪深・降雪量を取得
for i in range(0, len(RESORTS), 10):
    batch = RESORTS[i:i + 10]
    try:
        results = fetch_open_meteo_batch(batch)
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
            ok_meteo += 1
    except Exception as e:
        print(f"Open-Meteo batch {i} failed: {e}")

# 2. ポータルサイトからリフト稼働率・滑走可否・公式積雪量を取得して上書き
for rid, url in PORTAL_URLS.items():
    try:
        parsed = parse_portal(url)
        if parsed:
            entry = resorts_data.get(rid, {})
            if "snow" in parsed:
                entry["snow"] = parsed["snow"]
            if "liftRate" in parsed:
                entry["liftRate"] = parsed["liftRate"]
            if "status" in parsed:
                entry["note"] = parsed["status"] + (f"（リフト {parsed['liftText']}）" if "liftText" in parsed else "")
            resorts_data[rid] = entry
            ok_portal += 1
        time.sleep(0.8)  # 相手サーバーへの負荷軽減
    except Exception as e:
        print(f"Portal fetch failed for {rid}: {e}")

payload = {
    "updated_at": now_str,
    "source": f"Open-Meteo ({ok_meteo}/{len(RESORTS)}) + Portal ({ok_portal}/{len(PORTAL_URLS)})",
    "resorts": resorts_data,
}

out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Done at {now_str}: Open-Meteo {ok_meteo}/{len(RESORTS)}, Portal {ok_portal}/{len(PORTAL_URLS)}")
