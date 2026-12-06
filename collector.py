import json
import os
import random
import time
import requests
from datetime import datetime, timedelta, timezone

TARGET_REGIONS = {
    "마포구": {"cortarNo": "1144000000", "lat": 37.5567, "lon": 126.9237},
    "용산구": {"cortarNo": "1117000000", "lat": 37.5345, "lon": 126.9945},
    "서초구": {"cortarNo": "1165000000", "lat": 37.4919, "lon": 127.0076},
    "강남구": {"cortarNo": "1168000000", "lat": 37.5172, "lon": 127.0412},
    "송파구": {"cortarNo": "1171000000", "lat": 37.5048, "lon": 127.1045},
    "종로구": {"cortarNo": "1111000000", "lat": 37.5796, "lon": 126.9830},
}

PROPERTY_TYPES = "SG:GM:DDDGG"
DATA_FILE = "articles.json"
KST = timezone(timedelta(hours=9))


def load_existing():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_data(data):
    sorted_items = sorted(data.values(), key=lambda x: x.get("detected_at", ""), reverse=True)[:1000]
    trimmed = {item["atclNo"]: item for item in sorted_items}
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(trimmed, f, ensure_ascii=False, indent=2)


def fetch_regions():
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
        "Referer": "https://m.land.naver.com/",
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "X-Requested-With": "XMLHttpRequest"
    })
    try:
        session.get("https://m.land.naver.com/", timeout=10)
    except Exception:
        pass

    all_results = {}
    url = "https://m.land.naver.com/cluster/ajax/articleList"
    offset = 0.025

    for region_name, info in TARGET_REGIONS.items():
        articles = []
        lat, lon = info["lat"], info["lon"]
        for page in range(1, 3):
            params = {
                "rletTpCd": PROPERTY_TYPES,
                "tradTpCd": "A1:B1:B2",
                "z": "14",
                "lat": lat,
                "lon": lon,
                "btm": lat - offset,
                "lft": lon - offset,
                "top": lat + offset,
                "rgt": lon + offset,
                "cortarNo": info["cortarNo"],
                "sort": "dates",
                "page": page
            }
            try:
                res = session.get(url, params=params, timeout=10)
                if res.status_code == 200 and isinstance(res.json(), dict):
                    body = res.json().get("body", [])
                    if not body:
                        break
                    articles.extend(body)
                time.sleep(random.uniform(1.0, 2.0))
            except Exception as e:
                print(f"[{region_name}] 오류: {e}")
                break

        print(f"[{region_name}] 수집: {len(articles)}건")
        all_results[region_name] = articles
        time.sleep(random.uniform(1.0, 2.0))

    return all_results


def main():
    existing = load_existing()
    is_first_run = len(existing) == 0
    now_str = datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    fetched_map = fetch_regions()
    new_count = 0

    for region_name, items in fetched_map.items():
        for item in items:
            atcl_no = str(item.get("atclNo", ""))
            if not atcl_no or atcl_no in existing:
                continue

            trad_tp = item.get("tradTpNm", "")
            prc = item.get("hanPrc", "")
            rent_prc = item.get("rentPrc", "")
            price_str = f"{trad_tp} {prc}" + (f"/{rent_prc}" if rent_prc else "")

            cortar_nm = item.get("cortarNm", region_name)
            dtl_addr = item.get("atclNm", "")
            address_str = f"{cortar_nm} {dtl_addr}".strip()

            existing[atcl_no] = {
                "atclNo": atcl_no,
                "is_new": not is_first_run,
                "detected_at": now_str,
                "cfmYmd": item.get("atclCfmYmd", "-"),
                "region": region_name,
                "rletTpNm": item.get("rletTpNm", ""),
                "address": address_str,
                "price": price_str,
                "area": f"{item.get('spc1', '-')}㎡ / {item.get('spc2', '-')}㎡",
                "floor": item.get("flrInfo", "-"),
                "feature": item.get("atclFetrDesc", ""),
                "url": f"https://m.land.naver.com/article/info/{atcl_no}"
            }
            if not is_first_run:
                new_count += 1

    save_data(existing)
    print(f"완료 ({now_str}) - 총 {len(existing)}건 / 신규 {new_count}건")


if __name__ == "__main__":
    main()
