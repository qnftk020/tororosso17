import streamlit as st

st.set_page_config(page_title="아차", page_icon="🔔", layout="wide")

st.title("아차")
st.caption("놓친 검사를 제안하는 플러그인 · 이화 메디컬 랄프톤 Track 2")

st.markdown("""
**아차**는 EMR 옆에서 데이터를 읽기만 하는 플러그인입니다.
정해진 시간 안에 기대 검사가 빠진 환자를 찾아 제안하고, 팩별 놓친 검사 비율을 보여 줍니다.
오더와 판단은 의료진이 EMR에서 직접 합니다.

---

| 화면 | 설명 |
|------|------|
| **확인 필요 목록** | 감시 창 안에 기대 검사가 없는 환자 목록 (F2) |
| **놓친 검사 비율** | 팩별·병동별 미측정 비율과 처리 현황 (F5) |
| **놓친 검사 제안** | 어떤 검사를 언제 더하면 되는지 한 문장 제안 + 요청 초안 (F4) |

왼쪽 사이드바에서 화면을 선택하세요.
""")

from pathlib import Path
from packs.data_loader import InspireDataLoader

DATA_DIR = Path(__file__).parent / "data"
if InspireDataLoader.available(DATA_DIR):
    st.success("INSPIRE 데이터 감지됨 — 실제 데이터로 실행 중입니다.", icon="📊")
else:
    st.info("합성 데이터로 실행 중. `data/` 폴더에 INSPIRE CSV(cases, labs, medications)를 넣으면 실제 집계로 전환됩니다.", icon="ℹ️")
