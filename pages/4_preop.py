"""Pre-op: 수술 전 검사 계획 화면 (R3 칼륨)"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from dotenv import load_dotenv
load_dotenv()

import pandas as pd
import streamlit as st
from packs.base import PendingItem
from packs.r3_potassium import R3PotassiumPack, POTASSIUM_DRUGS
from synthetic.generate import make_r3_preop

st.set_page_config(page_title="Pre-op · 수술 전 검사 계획", layout="wide")
st.title("Pre-op · 수술 전 검사 계획")
st.caption("R3 조건 환자의 수술 후 칼륨 체크 계획을 미리 수립합니다")

use_ai = st.toggle("AI 제안 사용 (Layer 2)", value=True,
                   help="OFF: 템플릿 기반 / ON: Claude 호출")

df = make_r3_preop()
pack = R3PotassiumPack()


def evaluate_preop(df: pd.DataFrame) -> list[PendingItem]:
    items = []
    eligible = df[
        df["pre_med"].notna()
        & df["pre_med"].str.lower().isin(POTASSIUM_DRUGS)
        & (df["dialysis"] == False)
    ].copy()
    for _, row in eligible.iterrows():
        priority = (row.get("age", 0) >= 65) or (row.get("asa_class", 0) >= 3)
        rule_note = "65세 이상 또는 ASA 3+ — 수술 후 칼륨 체크 필요" if priority else "칼륨 영향 약물 복용 중"
        sched = row["surgery_scheduled_time"]
        sched_str = sched.strftime("%m/%d %H:%M") if pd.notna(sched) else "미정"
        items.append(PendingItem(
            patient_id=str(row["patient_id"]),
            pack_id=pack.pack_id,
            trigger_event=f"{row['pre_med']} 복용 중 · 수술 예정 {sched_str} ({row.get('surgery_type', '')})",
            trigger_time=sched,
            expected_test=pack.expected_test,
            window_hours=pack.window_hours,
            hours_elapsed=0.0,
            applied_rule=rule_note,
        ))
    return items


items = evaluate_preop(df)

if use_ai and items:
    from agents.suggestion import SuggestionAgent
    with st.spinner("Layer 2: 계획 초안 생성 중…"):
        items = SuggestionAgent().process(items)

# session_state 초기화
for item in items:
    pid = item.patient_id
    if f"preop_status_{pid}" not in st.session_state:
        st.session_state[f"preop_status_{pid}"] = "pending"
    if f"preop_note_{pid}" not in st.session_state:
        st.session_state[f"preop_note_{pid}"] = ""

# 집계 메트릭
total = len(items)
n_confirmed = sum(1 for i in items if st.session_state.get(f"preop_status_{i.patient_id}") == "confirmed")
n_modified  = sum(1 for i in items if st.session_state.get(f"preop_status_{i.patient_id}") == "modified")
n_excluded  = sum(1 for i in items if st.session_state.get(f"preop_status_{i.patient_id}") == "excluded")
n_pending   = total - n_confirmed - n_modified - n_excluded

c1, c2, c3, c4 = st.columns(4)
c1.metric("전체", total)
c2.metric("✅ 확정", n_confirmed)
c3.metric("✏️ 수정", n_modified)
c4.metric("🟡 대기", n_pending)

st.divider()

if not items:
    st.info("현재 R3 조건에 해당하는 수술 예정 환자가 없습니다.")
    st.stop()

BADGE = {
    "pending":   "🟡 대기",
    "confirmed": "🟢 확정",
    "modified":  "🔵 수정",
    "excluded":  "🔴 제외",
}

for item in items:
    pid = item.patient_id
    status = st.session_state.get(f"preop_status_{pid}", "pending")
    note   = st.session_state.get(f"preop_note_{pid}", "")

    with st.container(border=True):
        col_info, col_action = st.columns([3, 1])

        with col_info:
            st.markdown(f"**환자 {pid}** &nbsp; {BADGE[status]} &nbsp;·&nbsp; {item.trigger_event}")
            st.markdown(f"📋 {item.suggestion}")

            tag_val = item.action_tag.value if hasattr(item, "action_tag") else "—"
            st.caption(f"액션 태그: `{tag_val}` &nbsp;|&nbsp; 감시 창: {item.window_hours}h &nbsp;|&nbsp; 규칙: {item.applied_rule}")

            draft = item.request_draft or (
                f"[수술 전 검사 계획]\n"
                f"{item.expected_test} 검사: 수술 후 {item.window_hours}h 이내 시행 예정\n"
                f"사유: {item.applied_rule}"
            )
            st.code(draft, language="text")

            if status == "excluded":
                st.error(f"제외 사유: {note or '(미기록)'}")
            elif status in ("pending", "modified"):
                new_note = st.text_input(
                    "메모",
                    value=note,
                    key=f"note_input_{pid}",
                    placeholder="수정 사유 또는 메모를 입력하세요…",
                    label_visibility="collapsed",
                )
                st.session_state[f"preop_note_{pid}"] = new_note

        with col_action:
            st.markdown("**계획 처리**")

            if st.button("✅ 확정", key=f"confirm_{pid}", use_container_width=True,
                         disabled=(status == "confirmed")):
                st.session_state[f"preop_status_{pid}"] = "confirmed"
                st.rerun()

            if st.button("✏️ 수정", key=f"modify_{pid}", use_container_width=True,
                         disabled=(status == "modified")):
                st.session_state[f"preop_status_{pid}"] = "modified"
                st.rerun()

            if st.button("❌ 제외", key=f"exclude_{pid}", use_container_width=True,
                         disabled=(status == "excluded")):
                cur_note = st.session_state.get(f"preop_note_{pid}", "")
                if cur_note.strip():
                    st.session_state[f"preop_status_{pid}"] = "excluded"
                    st.rerun()
                else:
                    st.warning("제외 사유를 먼저 입력하세요.")
