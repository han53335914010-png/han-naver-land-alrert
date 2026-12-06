import json
import os
import pandas as pd
import streamlit as st

st.set_page_config(page_title="상급지 부동산 매물 알리미", layout="wide")

# 간단한 접속 비밀번호 보호 (원하는 비밀번호로 수정 가능)
ACCESS_PASSWORD = "1234"

if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    st.title("🔒 상급지 부동산 신규 매물 알리미")
    pwd = st.text_input("접속 비밀번호를 입력하세요", type="password")
    if st.button("접속하기"):
        if pwd == ACCESS_PASSWORD:
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("비밀번호가 일치하지 않습니다.")
    st.stop()

st.title("🏢 상급지 신규 매물 알리미 (상가·건물·단독/다가구)")

DATA_FILE = "articles.json"
if not os.path.exists(DATA_FILE):
    st.info("아직 첫 데이터 수집이 진행 중입니다. 약 2~3분 후 새로고침해 주세요.")
    st.stop()

with open(DATA_FILE, "r", encoding="utf-8") as f:
    raw_data = json.load(f)

df = pd.DataFrame(list(raw_data.values()))
if df.empty:
    st.warning("수집된 매물이 없습니다.")
    st.stop()

# 상단 필터 UI (PC와 스마트폰 모두 터치하기 편하게 배치)
col1, col2, col3, col4 = st.columns([2, 2, 2, 1])

with col1:
    status_opt = st.selectbox("구분 필터", ["전체", "신규매물만 보기", "기존매물만 보기"])
with col2:
    regions = ["전체"] + sorted(df["region"].unique().tolist())
    region_opt = st.selectbox("자치구 필터", regions)
with col3:
    types = ["전체", "상가", "건물", "단독/다가구"]
    type_opt = st.selectbox("매물유형 필터", types)
with col4:
    st.write("")
    st.write("")
    if st.button("🔄 새로고침"):
        st.rerun()

# 필터링 적용
filtered = df.copy()
if status_opt == "신규매물만 보기":
    filtered = filtered[filtered["is_new"] == True]
elif status_opt == "기존매물만 보기":
    filtered = filtered[filtered["is_new"] == False]

if region_opt != "전체":
    filtered = filtered[filtered["region"] == region_opt]

if type_opt != "전체":
    filtered = filtered[filtered["rletTpNm"].str.contains(type_opt, na=False)]

filtered["구분"] = filtered["is_new"].apply(lambda x: "🆕 신규매물" if x else "기존매물")

st.markdown(f"**검색 결과: 총 {len(filtered)}건** (최신 수집순 정렬)")

display_cols = ["구분", "detected_at", "cfmYmd", "region", "rletTpNm", "address", "price", "area", "floor", "feature", "url"]
renamed = filtered[display_cols].rename(columns={
    "detected_at": "수집시각",
    "cfmYmd": "등록일",
    "region": "자치구",
    "rletTpNm": "유형",
    "address": "소재지",
    "price": "거래/가격",
    "area": "면적",
    "floor": "층수",
    "feature": "매물특징",
    "url": "상세링크"
})

st.dataframe(
    renamed,
    use_container_width=True,
    height=650,
    hide_index=True,
    column_config={
        "상세링크": st.column_config.LinkColumn("네이버부동산", display_text="매물열기 🔗")
    }
)
