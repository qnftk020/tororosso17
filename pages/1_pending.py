"""F2: 확인 필요 목록"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import streamlit as st
import pandas as pd
from packs import REGISTRY
from synthetic.generate import make_r1, make_r2

st.set_page_config(page_title="확인 필요 목록", layout="wide")
st.title("확인 필요 목록")
st.caption("감시 창 안에 기대 검사가 없는 환자 — 의료진이 확인·보류 처리")

enabled_packs = st.multiselect(
    "활성 팩",
    options=list(REGISTRY.keys()),
    default=list(REGISTRY.keys()),
    format_func=lambda k: f"{k} · {REGISTRY[k]().name}",
)

DATA_MAP = {"R1": make_r1(), "R2": make_r2()}

rows = []
for pack_id in enabled_packs:
    pack = REGISTRY[pack_id]()
    items = pack.evaluate(DATA_MAP[pack_id])
    for item in items:
        rows.append({
            "팩": item.pack_id,
            "환자 ID": item.patient_id,
            "촉발 사건": item.trigger_event,
            "경과 (시간)": f"{item.hours_elapsed:.1f}h",
            "기대 검사": item.expected_test,
            "감시 창": f"{item.window_hours}h",
            "적용 규칙": item.applied_rule,
            "상태": item.status,
        })

if rows:
    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True, hide_index=True)
    st.caption(f"총 {len(rows)}건")
else:
    st.success("감시 창 안에 확인 필요 항목이 없습니다.")
