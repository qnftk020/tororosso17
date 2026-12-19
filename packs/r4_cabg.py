import pandas as pd
from packs.base import BasePack, PendingItem

POTASSIUM_HIGH = 5.5
POTASSIUM_LOW = 3.5


class R4CABGPack(BasePack):
    pack_id = "R4"
    name = "관상동맥우회술 후 칼륨"
    trigger_description = "CPB(체외순환) 종료 후 칼륨 24h 미측정"
    expected_test = "칼륨"
    window_hours = 24

    def evaluate(self, df: pd.DataFrame) -> list[PendingItem]:
        now = pd.Timestamp.now()
        items = []

        eligible = df[
            df["cpb_off_time"].notna()
            & (df["dialysis"] == False)
        ].copy()

        for _, row in eligible.iterrows():
            elapsed = (now - row["cpb_off_time"]).total_seconds() / 3600
            if elapsed > self.window_hours:
                continue
            if pd.notna(row.get("potassium_time")):
                continue

            items.append(PendingItem(
                patient_id=str(row["patient_id"]),
                pack_id=self.pack_id,
                trigger_event="CPB 종료",
                trigger_time=row["cpb_off_time"],
                expected_test=self.expected_test,
                window_hours=self.window_hours,
                hours_elapsed=elapsed,
                applied_rule="관상동맥우회술 후 24h 내 칼륨 측정 — 부정맥 예방 모니터링",
            ))

        return items

    def evaluate_postop(self, df: pd.DataFrame) -> list[PendingItem]:
        """Post-op 트리거 A: CPB 후 K+ 이상 범위 → 반복 측정 / 협진"""
        items = []
        now = pd.Timestamp.now()

        mask_a = (
            df["potassium_value"].notna()
            & (
                (df["potassium_value"].astype(float) > POTASSIUM_HIGH) |
                (df["potassium_value"].astype(float) < POTASSIUM_LOW)
            )
            & (df["dialysis"] == False)
        )
        for _, row in df[mask_a].iterrows():
            k = float(row["potassium_value"])
            elapsed = (now - row["potassium_time"]).total_seconds() / 3600
            if k > POTASSIUM_HIGH:
                rule_note = f"K+ {k} > {POTASSIUM_HIGH}: 반복 측정 + 흉부외과 협진 고려"
                direction = "고칼륨"
            else:
                rule_note = f"K+ {k} < {POTASSIUM_LOW}: 반복 측정 + 순환기내과 협진 고려"
                direction = "저칼륨"
            items.append(PendingItem(
                patient_id=str(row["patient_id"]),
                pack_id=self.pack_id,
                trigger_event=f"K+ {k} mmol/L 측정 ({direction})",
                trigger_time=row["potassium_time"],
                expected_test="칼륨 반복 측정",
                window_hours=24,
                hours_elapsed=elapsed,
                applied_rule=rule_note,
                potassium_value=k,
            ))

        return items

    def compute_rate(self, df: pd.DataFrame) -> dict:
        eligible = df[
            df["cpb_off_time"].notna()
            & (df["dialysis"] == False)
        ]
        total = len(eligible)
        measured = eligible["potassium_time"].notna().sum()
        missing = total - measured
        return {
            "pack_id": self.pack_id,
            "name": self.name,
            "total": total,
            "measured": int(measured),
            "missing": int(missing),
            "missing_rate": round(missing / total, 4) if total else 0.0,
        }
