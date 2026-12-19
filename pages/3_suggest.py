"""F4: 놓친 검사 제안 — Layer 2 (SuggestionAgent) + Layer 3 (RoutingAgent) 연동"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from dotenv import load_dotenv
load_dotenv()

import streamlit as st
from packs import REGISTRY
from synthetic.generate import make_r1, make_r2, make_r3

st.set_page_config(page_title="놓친 검사 제안", layout="wide")
st.title("놓친 검사 제안")
st.caption("어떤 검사를 언제 더하면 되는지 한 문장 제안과 요청 초안")

# --- AI 에이전트 사용 여부 토글 ---
use_ai = st.toggle("AI 에이전트 사용 (Layer 2·3)", value=True,
                   help="OFF: 템플릿 기반 제안 / ON: AWS Bedrock Claude 호출")

DATA_MAP = {"R1": make_r1(), "R2": make_r2(), "R3": make_r3()}

# Layer 1: 스크리닝
all_items = []
for pack_id, PackClass in REGISTRY.items():
    pack = PackClass()
    items = pack.evaluate(DATA_MAP[pack_id])
    all_items.extend(items)

# Layer 2·3: AI 에이전트 (use_ai=True일 때만, 팩당 상위 10건만)
AI_LIMIT_PER_PACK = 10

if use_ai and all_items:
    from agents.suggestion import SuggestionAgent
    from agents.routing import RoutingAgent

    by_pack_tmp: dict = {}
    for item in all_items:
        by_pack_tmp.setdefault(item.pack_id, []).append(item)

    ai_items = []
    for items in by_pack_tmp.values():
        ai_items.extend(items[:AI_LIMIT_PER_PACK])

    n = len(ai_items)
    with st.spinner(f"Layer 2: 제안 생성 중… ({n}건)"):
        ai_items = SuggestionAgent().process(ai_items)
    with st.spinner(f"Layer 3: 협진 라우팅 판단 중… ({n}건)"):
        ai_items = RoutingAgent().process(ai_items)

    ai_ids = {(i.pack_id, i.patient_id) for i in ai_items}
    rest = [i for i in all_items if (i.pack_id, i.patient_id) not in ai_ids]
    all_items = ai_items + rest

# --- 화면 렌더링 ---
by_pack: dict = {}
for item in all_items:
    by_pack.setdefault(item.pack_id, []).append(item)

for pack_id, items in by_pack.items():
    pack = REGISTRY[pack_id]()
    with st.expander(f"{pack_id} · {pack.name} — {len(items)}건", expanded=True):
        for item in items:
            with st.container(border=True):
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.markdown(
                        f"**환자 {item.patient_id}** · {item.trigger_event} → "
                        f"{item.hours_elapsed:.0f}시간 경과"
                    )
                    st.markdown(f"💡 {item.suggestion}")
                    draft = item.request_draft or (
                        f"{item.expected_test} 검사 추가 요청드립니다.\n"
                        f"사유: {item.applied_rule} / 촉발 사건 후 {item.hours_elapsed:.0f}시간"
                    )
                    st.code(f"[요청 초안]\n{draft}", language="text")

                    # Layer 3: 협진 라우팅
                    if item.needs_consult:
                        st.warning(
                            f"🏥 협진 고려 → **{item.consult_dept}**  \n{item.routing_reason}"
                        )
                    elif item.routing_reason:
                        st.caption(f"협진 불필요 · {item.routing_reason}")

                with col2:
                    st.markdown("**처리**")
                    st.button("확인", key=f"confirm_{pack_id}_{item.patient_id}")
                    st.button("보류", key=f"defer_{pack_id}_{item.patient_id}")
