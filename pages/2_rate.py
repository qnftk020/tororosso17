"""F5: 놓친 검사 비율"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import streamlit as st
import pandas as pd
from pathlib import Path
from packs import REGISTRY
from packs.data_loader import InspireDataLoader
from synthetic.generate import make_r1, make_r2, make_r3

st.set_page_config(page_title="놓친 검사 비율", layout="wide")
st.title("놓친 검사 비율")
st.caption("팩별 대상 중 감시 창 안에 검사하지 않은 비율 — 사람별로는 나누지 않음")

DATA_DIR = Path(__file__).parent.parent / "data"
USE_INSPIRE = InspireDataLoader.available(DATA_DIR)

if USE_INSPIRE:
    loader = InspireDataLoader(DATA_DIR)
    st.info("INSPIRE 데이터 사용 중 (전체 케이스 집계)", icon="📊")
    DATA_MAP = {
        "R1": loader.get_r1_df,
        "R2": loader.get_r2_df,
        "R3": loader.get_r3_df,
    }
else:
    DATA_MAP = {
        "R1": make_r1,
        "R2": make_r2,
        "R3": make_r3,
    }

summary_rows = []
for pack_id, PackClass in REGISTRY.items():
    if pack_id not in DATA_MAP:
        continue
    try:
        df = DATA_MAP[pack_id]()
        pack = PackClass()
        rate = pack.compute_rate(df)
        summary_rows.append({
            "팩": rate["pack_id"],
            "이름": rate["name"],
            "대상": rate["total"],
            "측정": rate["measured"],
            "미측정": rate["missing"],
            "놓친 검사 비율": f"{rate['missing_rate']*100:.1f}%",
        })
    except Exception as e:
        st.warning(f"{pack_id} 집계 실패: {e}")

if summary_rows:
    st.dataframe(pd.DataFrame(summary_rows), use_container_width=True, hide_index=True)

st.markdown("---")
source_note = "INSPIRE 실제 데이터" if USE_INSPIRE else "합성 데이터"
st.caption(
    f"현재 데이터 소스: {source_note}. "
    "INSPIRE 기저값 — R1 94.0% (설명되는 경우 제외 시 57.3%), R2 69.5% (39.5%). "
    "놓친 검사 비율에는 임상적으로 필요 없어 생략한 경우가 섞여 있으므로 "
    "잘못된 진료의 비율로 읽지 않는다."
)
