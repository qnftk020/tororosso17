import pandas as pd
from packs.base import BasePack, PendingItem

# R1: 수술 후 심근손상
# 촉발: 65세 이상 외과 수술 뒤 수술실 퇴실 (ICU 미입실)
# 우선: ASA 3 이상 또는 응급 수술
# 기대 검사: 트로포닌, 퇴실 후 48시간


class R1TroponinPack(BasePack):
    pack_id = "R1"
    name = "수술 후 심근손상"
    trigger_description = "65세 이상 외과 수술 후 수술실 퇴실 (ICU 미입실)"
    expected_test = "트로포닌"
    window_hours = 48

    # 필수 컬럼: patient_id, age, or_exit_time, icu_admission, troponin_time (NaT if missing)
    # 선택 컬럼: asa_class, emergency_surgery

    def evaluate(self, df: pd.DataFrame) -> list[PendingItem]:
        now = pd.Timestamp.now()
        items = []

        eligible = df[
            (df["age"] >= 65)
            & (df["icu_admission"] == False)
            & (df["or_exit_time"].notna())
        ].copy()

        for _, row in eligible.iterrows():
            elapsed = (now - row["or_exit_time"]).total_seconds() / 3600
            if elapsed > self.window_hours:
                continue
            if pd.notna(row.get("troponin_time")):
                continue

            priority = (row.get("asa_class", 0) >= 3) or row.get("emergency_surgery", False)
            rule_note = "ASA 3+ 또는 응급 수술 우선" if priority else "65세 이상 외과 수술 퇴실"

            items.append(PendingItem(
                patient_id=str(row["patient_id"]),
                pack_id=self.pack_id,
                trigger_event="수술실 퇴실",
                trigger_time=row["or_exit_time"],
                expected_test=self.expected_test,
                window_hours=self.window_hours,
                hours_elapsed=elapsed,
                applied_rule=rule_note,
            ))

        return items

    def compute_rate(self, df: pd.DataFrame) -> dict:
        eligible = df[
            (df["age"] >= 65)
            & (df["icu_admission"] == False)
            & (df["or_exit_time"].notna())
        ]
        total = len(eligible)
        measured = eligible["troponin_time"].notna().sum()
        missing = total - measured
        return {
            "pack_id": self.pack_id,
            "name": self.name,
            "total": total,
            "measured": int(measured),
            "missing": int(missing),
            "missing_rate": round(missing / total, 4) if total else 0.0,
        }
