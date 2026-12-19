"""F4: 놓친 검사 제안"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import streamlit as st
import pandas as pd
from packs import REGISTRY
from synthetic.generate import make_r1, make_r2

st.set_page_config(page_title="놓친 검사 제안", layout="wide")
st.title("놓친 검사 제안")
st.caption("어떤 검사를 언제 더하면 되는지 한 문장 제안과 요청 초안")

DATA_MAP = {"R1": make_r1(), "R2": make_r2()}

for pack_id, PackClass in REGISTRY.items():
    pack = PackClass()
    items = pack.evaluate(DATA_MAP[pack_id])
    if not items:
        continue

    with st.expander(f"{pack_id} · {pack.name} — {len(items)}건", expanded=True):
        for item in items:
            with st.container(border=True):
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.markdown(f"**환자 {item.patient_id}** · {item.trigger_event} → {item.hours_elapsed:.0f}시간 경과")
                    st.markdown(f"💡 {item.suggestion}")
                    st.code(
                        f"[요청 초안]\n{item.expected_test} 검사 추가 요청드립니다.\n"
                        f"사유: {item.applied_rule} / 촉발 사건 후 {item.hours_elapsed:.0f}시간",
                        language="text",
                    )
                with col2:
                    st.markdown("**처리**")
                    st.button("확인", key=f"confirm_{pack_id}_{item.patient_id}")
                    st.button("보류", key=f"defer_{pack_id}_{item.patient_id}")
