import json
import os
import random
from datetime import datetime, timedelta, timezone
from playwright.sync_api import sync_playwright

TARGET_REGIONS = {
    "마포구": {"lat": 37.5567, "lon": 126.9237},
    "용산구": {"lat": 37.5345, "lon": 126.9945},
    "서초구": {"lat": 37.4919, "lon": 127.0076},
    "강남구": {"lat": 37.5172, "lon": 127.0412},
    "송파구": {"lat": 37.5048, "lon": 127.1045},
    "종로구": {"lat": 37.5796, "lon": 126.9830},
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
    # 최신 1,000건만 유지하여 용량 최적화
    sorted_items = sorted(data.values(), key=lambda x: x.get("detected_at", ""), reverse=True)[:1000]
    trimmed = {item["atclNo"]: item for item in sorted_items}
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(trimmed, f, ensure_ascii=False, indent=2)


def fetch_regions():
    all_results = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"]
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            viewport={"width": 1600, "height": 950}
        )
        page = context.new_page()

        for region_name, info in TARGET_REGIONS.items():
            captured = []

            def handle_response(response):
                if "/api/articles" in response.url and response.status == 200:
                    try:
                        body = response.json().get("articleList", [])
                        for item in body:
                            captured.append(item)
                    except Exception:
                        pass

            page.on("response", handle_response)
            target_url = (
                f"https://new.land.naver.com/offices?"
                f"ms={info['lat']},{info['lon']},15&a={PROPERTY_TYPES}&b=A1:B1:B2&e=RETAIL"
            )
            try:
                page.goto(target_url, wait_until="domcontentloaded", timeout=20000)
                page.wait_for_timeout(2000)

                sort_btn = page.locator("a:has-text('최신순'), button:has-text('최신순')")
                if sort_btn.count() > 0:
                    sort_btn.first.click(force=True, timeout=3000)
                    page.wait_for_timeout(1500)

                list_panel = page.locator(".item_list--article")
                if list_panel.count() > 0:
                    for _ in range(2):
                        list_panel.first.evaluate("el => el.scrollTop = el.scrollHeight")
                        page.wait_for_timeout(1000)
            except Exception as e:
                print(f"[{region_name}] 지연: {e}")

            page.remove_listener("response", handle_response)
            unique_map = {str(x.get("articleNo")): x for x in captured if x.get("articleNo")}
            print(f"[{region_name}] 수집: {len(unique_map)}건")
            all_results[region_name] = list(unique_map.values())
            page.wait_for_timeout(random.randint(1000, 2000))

        browser.close()
    return all_results


def main():
    existing = load_existing()
    is_first_run = len(existing) == 0
    now_str = datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    fetched_map = fetch_regions()
    new_count = 0

    for region_name, items in fetched_map.items():
        for item in items:
            atcl_no = str(item.get("articleNo", ""))
            if not atcl_no or atcl_no in existing:
                continue

            trad_tp = item.get("tradeTypeName", "")
            prc = item.get("dealOrWarrantPrc", "")
            rent_prc = item.get("rentPrc", "")
            price_str = f"{trad_tp} {prc}" + (f"/{rent_prc}" if rent_prc else "")

            cortar_nm = item.get("cortarName", region_name)
            dtl_addr = item.get("articleName", "")
            address_str = f"{cortar_nm} {dtl_addr}".strip()

            existing[atcl_no] = {
                "atclNo": atcl_no,
                "is_new": not is_first_run,
                "detected_at": now_str,
                "cfmYmd": item.get("articleConfirmYmd", "-"),
                "region": region_name,
                "rletTpNm": item.get("realEstateTypeName", ""),
                "address": address_str,
                "price": price_str,
                "area": f"{item.get('area1', '-')}㎡ / {item.get('area2', '-')}㎡",
                "floor": item.get("floorInfo", "-"),
                "feature": item.get("articleFeatureDesc", ""),
                "url": f"https://new.land.naver.com/articles/{atcl_no}"
            }
            if not is_first_run:
                new_count += 1

    save_data(existing)
    print(f"완료 ({now_str}) - 신규 {new_count}건 추가됨")


if __name__ == "__main__":
    main()
