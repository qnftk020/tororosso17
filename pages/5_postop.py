"""Post-op: 수술 후 추가 검사 제안 화면 (R4 CABG 칼륨)"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from dotenv import load_dotenv
load_dotenv()

import streamlit as st
from packs.r4_cabg import R4CABGPack
from synthetic.generate import make_r4_cabg_postop

st.set_page_config(page_title="Post-op · 수술 후 추가 검사 제안", layout="wide")
st.title("Post-op · 수술 후 추가 검사 제안")
st.caption("CPB 후 K+ 결과값 기반으로 추가 검사를 동적으로 제안합니다 (R4 CABG)")

use_ai = st.toggle("AI 제안 사용 (Layer 2·3)", value=True,
                   help="OFF: 템플릿 기반 / ON: Claude 호출")

df = make_r4_cabg_postop()
pack = R4CABGPack()
items = pack.evaluate_postop(df)

if use_ai and items:
    from agents.suggestion import SuggestionAgent
    from agents.routing import RoutingAgent
    with st.spinner("Layer 2: 추가 제안 생성 중…"):
        items = SuggestionAgent().process(items)
    with st.spinner("Layer 3: 협진 라우팅 판단 중…"):
        items = RoutingAgent().process(items)

trigger_a = [i for i in items if i.potassium_value is not None]
trigger_b = [i for i in items if i.potassium_value is None]

c1, c2, c3 = st.columns(3)
c1.metric("전체 제안", len(items))
c2.metric("결과값 기반 (트리거 A)", len(trigger_a))
c3.metric("약물 변화 기반 (해당 없음)", len(trigger_b))

st.divider()

if not items:
    st.info("현재 추가 제안 항목이 없습니다.")
    st.stop()

for label, group in [
    ("📊 결과값 기반 — K+ 경계 이탈 (트리거 A)", trigger_a),
    ("💊 약물 변화 기반 — 신규 R3 약물 (트리거 B)", trigger_b),
]:
    if not group:
        continue
    with st.expander(f"{label} — {len(group)}건", expanded=True):
        for item in group:
            pid = item.patient_id
            with st.container(border=True):
                col_info, col_action = st.columns([3, 1])

                with col_info:
                    # K+ 수치 강조 (트리거 A)
                    if item.potassium_value is not None:
                        k = item.potassium_value
                        k_badge = "🔴 고칼륨" if k > 5.5 else "🔵 저칼륨"
                        st.markdown(
                            f"**환자 {pid}** &nbsp; {k_badge} K+ **{k} mmol/L** &nbsp;·&nbsp; {item.trigger_event}"
                        )
                    else:
                        st.markdown(f"**환자 {pid}** &nbsp;·&nbsp; {item.trigger_event}")

                    st.markdown(f"💡 {item.suggestion}")

                    tag_val = item.action_tag.value if hasattr(item, "action_tag") else "—"
                    st.caption(
                        f"액션 태그: `{tag_val}` &nbsp;|&nbsp; 감시 창: {item.window_hours}h"
                        f" &nbsp;|&nbsp; 경과: {item.hours_elapsed:.0f}h"
                    )

                    draft = item.request_draft or (
                        f"{item.expected_test} 추가 요청\n사유: {item.applied_rule}"
                    )
                    st.code(draft, language="text")

                    if item.needs_consult:
                        st.warning(
                            f"🏥 협진 고려 → **{item.consult_dept}**  \n{item.routing_reason}"
                        )
                    elif item.routing_reason:
                        st.caption(f"협진 불필요 · {item.routing_reason}")

                with col_action:
                    st.markdown("**처리**")
                    st.button("확인", key=f"confirm_{pid}", use_container_width=True)
                    st.button("보류", key=f"defer_{pid}", use_container_width=True)
