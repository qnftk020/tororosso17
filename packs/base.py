from dataclasses import dataclass, field
from typing import Optional
import pandas as pd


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

    @property
    def suggestion(self) -> str:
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
