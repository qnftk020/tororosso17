import pandas as pd
from packs.base import BasePack, PendingItem

POTASSIUM_DRUGS = {"furosemide", "enalapril", "lisinopril", "spironolactone"}
POTASSIUM_HIGH = 5.5
POTASSIUM_LOW = 3.5


class R3PotassiumPack(BasePack):
    pack_id = "R3"
    name = "칼륨 영향 약물 후 칼륨"
    trigger_description = "푸로세미드·에날라프릴·리시노프릴·스피로노락톤 첫 투여"
    expected_test = "칼륨"
    window_hours = 72

    def evaluate(self, df: pd.DataFrame) -> list[PendingItem]:
        now = pd.Timestamp.now()
        items = []

        eligible = df[
            df["drug_name"].str.lower().isin(POTASSIUM_DRUGS)
            & (df["dialysis"] == False)
            & (df["drug_time"].notna())
        ].copy()

        eligible = eligible.sort_values("drug_time").drop_duplicates("patient_id", keep="first")

        for _, row in eligible.iterrows():
            elapsed = (now - row["drug_time"]).total_seconds() / 3600
            if elapsed > self.window_hours:
                continue
            if pd.notna(row.get("potassium_time")):
                continue

            priority = (row.get("age", 0) >= 65) or (row.get("asa_class", 0) >= 3)
            rule_note = "65세 이상 또는 ASA 3+ 우선" if priority else "칼륨 영향 약물 첫 투여"

            items.append(PendingItem(
                patient_id=str(row["patient_id"]),
                pack_id=self.pack_id,
                trigger_event=f"{row['drug_name']} 첫 투여",
                trigger_time=row["drug_time"],
                expected_test=self.expected_test,
                window_hours=self.window_hours,
                hours_elapsed=elapsed,
                applied_rule=rule_note,
            ))

        return items

    def evaluate_postop(self, df: pd.DataFrame) -> list[PendingItem]:
        """Post-op 플로우: 트리거 A(K+ 이상 범위) + 트리거 B(신규 약물 72h 이내)."""
        items = []
        now = pd.Timestamp.now()

        # 트리거 A: K+ 측정 완료 + 이상 범위 → 반복 측정 필요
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
                rule_note = f"K+ {k} > {POTASSIUM_HIGH}: 반복 측정 + 신장내과 협진 고려"
                direction = "고칼륨"
            else:
                rule_note = f"K+ {k} < {POTASSIUM_LOW}: 반복 측정 + 보충 여부 확인"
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

        # 트리거 B: 수술 후 신규 R3 약물 투여 + 72h 이내, K+ 미측정
        mask_b = (
            df["post_op_drug"].fillna("").str.lower().isin(POTASSIUM_DRUGS)
            & (df["dialysis"] == False)
            & df["post_op_drug_time"].notna()
            & (~df["potassium_measured"].fillna(False))
        )
        for _, row in df[mask_b].iterrows():
            elapsed = (now - row["post_op_drug_time"]).total_seconds() / 3600
            if elapsed > self.window_hours:
                continue
            items.append(PendingItem(
                patient_id=str(row["patient_id"]),
                pack_id=self.pack_id,
                trigger_event=f"{row['post_op_drug']} 수술 후 신규 추가",
                trigger_time=row["post_op_drug_time"],
                expected_test=self.expected_test,
                window_hours=self.window_hours,
                hours_elapsed=elapsed,
                applied_rule="수술 후 R3 약물 신규 투여 — 72h 내 칼륨 측정 필요",
                trigger_drug=str(row["post_op_drug"]).lower(),
            ))

        return items

    def compute_rate(self, df: pd.DataFrame) -> dict:
        eligible = df[
            df["drug_name"].str.lower().isin(POTASSIUM_DRUGS)
            & (df["dialysis"] == False)
            & (df["drug_time"].notna())
        ].drop_duplicates("patient_id", keep="first")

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
