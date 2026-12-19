"""F2: 확인 필요 목록"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import streamlit as st
import pandas as pd
from pathlib import Path
from packs import REGISTRY
from packs.data_loader import InspireDataLoader
from synthetic.generate import make_r1, make_r2, make_r3

st.set_page_config(page_title="확인 필요 목록", layout="wide")
st.title("확인 필요 목록")
st.caption("감시 창 안에 기대 검사가 없는 환자 — 의료진이 확인·보류 처리")

DATA_DIR = Path(__file__).parent.parent / "data"
USE_INSPIRE = InspireDataLoader.available(DATA_DIR)

SYNTHETIC_FALLBACK = {
    "R1": make_r1,
    "R2": make_r2,
    "R3": make_r3,
}

if USE_INSPIRE:
    loader = InspireDataLoader(DATA_DIR)

def _get_df(pack_id: str, for_pending: bool = True):
    """INSPIRE 데이터가 비어있으면 합성 데이터로 fallback."""
    if not USE_INSPIRE:
        return SYNTHETIC_FALLBACK[pack_id]()
    getter = getattr(loader, f"get_{pack_id.lower()}_df")
    df = getter(for_pending=for_pending)
    if df.empty:
        return SYNTHETIC_FALLBACK[pack_id]()
    return df

enabled_packs = st.multiselect(
    "활성 팩",
    options=list(REGISTRY.keys()),
    default=list(REGISTRY.keys()),
    format_func=lambda k: f"{k} · {REGISTRY[k]().name}",
)

# 데이터 소스 표시
if USE_INSPIRE:
    inspire_packs, synthetic_packs = [], []
    for pid in enabled_packs:
        getter = getattr(loader, f"get_{pid.lower()}_df")
        df_check = getter(for_pending=True)
        (inspire_packs if not df_check.empty else synthetic_packs).append(pid)
    msg = ""
    if inspire_packs:
        msg += f"**{', '.join(inspire_packs)}**: Synthetic INSPIRE 데이터 (미측정 케이스를 현재 시각 기준으로 표시)"
    if synthetic_packs:
        msg += f"  \n**{', '.join(synthetic_packs)}**: 합성 데이터 (해당 약물 없음)"
    if msg:
        st.info(msg, icon="📊")

rows = []
for pack_id in enabled_packs:
    try:
        df = _get_df(pack_id)
        pack = REGISTRY[pack_id]()
        items = pack.evaluate(df)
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
    except Exception as e:
        st.warning(f"{pack_id} 로드 실패: {e}")

if rows:
    df_out = pd.DataFrame(rows)
    st.dataframe(df_out, use_container_width=True, hide_index=True)
    st.caption(f"총 {len(rows)}건")
else:
    st.success("감시 창 안에 확인 필요 항목이 없습니다.")
