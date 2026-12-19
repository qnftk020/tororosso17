"""F5: 놓친 검사 비율"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import streamlit as st
import pandas as pd
from packs import REGISTRY
from synthetic.generate import make_r1, make_r2

st.set_page_config(page_title="놓친 검사 비율", layout="wide")
st.title("놓친 검사 비율")
st.caption("팩별 대상 중 감시 창 안에 검사하지 않은 비율 — 사람별로는 나누지 않음")

DATA_MAP = {"R1": make_r1(), "R2": make_r2()}

summary_rows = []
for pack_id, PackClass in REGISTRY.items():
    pack = PackClass()
    rate = pack.compute_rate(DATA_MAP[pack_id])
    summary_rows.append({
        "팩": rate["pack_id"],
        "이름": rate["name"],
        "대상": rate["total"],
        "측정": rate["measured"],
        "미측정": rate["missing"],
        "놓친 검사 비율": f"{rate['missing_rate']*100:.1f}%",
    })

st.dataframe(pd.DataFrame(summary_rows), use_container_width=True, hide_index=True)

st.markdown("---")
st.caption(
    "INSPIRE R1 기저값 6.0%, R2 기저값 30.5%. "
    "놓친 검사 비율에는 임상적으로 필요 없어 생략한 경우가 섞여 있으므로 "
    "잘못된 진료의 비율로 읽지 않는다."
)
