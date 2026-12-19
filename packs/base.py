from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
import pandas as pd


class ActionTag(str, Enum):
    PLAN_LAB = "plan_lab"       # Pre-op: 수술 후 검사 계획 초안
    STAT_LAB = "stat_lab"       # Post-op 트리거 B: 신규 약물 후 72h 신속 검사
    REPEAT_LAB = "repeat_lab"   # Post-op 트리거 A: K+ 이상 반복 측정
    CONSULT_REQ = "consult_req" # 협진 요청 예비 태깅 (Layer 3 확정 후 활성)
    TBD = "tbd"                 # 미확정 fallback


@dataclass
class PendingItem:
    patient_id: str
    pack_id: str
    trigger_event: str        # 촉발 사건
    trigger_time: pd.Timestamp
    expected_test: str        # 기대 검사
    window_hours: int         # 감시 창 (시간)
    hours_elapsed: float      # 경과 시간
    applied_rule: str         # 적용 규칙 한 줄 설명
    status: str = "pending"   # pending | ordered | deferred
    defer_reason: Optional[str] = None
    # Layer 2 출력 필드 (SuggestionAgent가 채움)
    action_tag: ActionTag = ActionTag.TBD
    suggestion_text: Optional[str] = None
    request_draft: Optional[str] = None
    # 트리거 약물명 (트리거 B에서 채움 — 트리거 A는 None)
    trigger_drug: Optional[str] = None
    # Post-op 결과값 필드
    potassium_value: Optional[float] = None   # R3 하위호환
    electrolyte_name: Optional[str] = None    # "K" | "Na" | "Ca" | "Mg" | "Cl" | "tCO2"
    electrolyte_value: Optional[float] = None # 측정값
    electrolyte_unit: Optional[str] = None    # "mmol/L" | "mg/dL"
    # Layer 3 출력 필드 (RoutingAgent가 채움)
    needs_consult: Optional[bool] = None
    consult_dept: Optional[str] = None
    routing_reason: Optional[str] = None

    @property
    def suggestion(self) -> str:
        if self.suggestion_text:
            return self.suggestion_text
        return f"다음 채혈에 {self.expected_test} 추가 (퇴실 후 {self.hours_elapsed:.0f}시간 경과)"


class BasePack:
    pack_id: str = ""
    name: str = ""
    trigger_description: str = ""
    expected_test: str = ""
    window_hours: int = 48

    def evaluate(self, df: pd.DataFrame) -> list[PendingItem]:
        raise NotImplementedError

    def compute_rate(self, df: pd.DataFrame) -> dict:
        """
        Returns {"total": int, "measured": int, "missing": int, "missing_rate": float}
        """
        raise NotImplementedError
