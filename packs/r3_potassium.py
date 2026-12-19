import pandas as pd
from packs.base import BasePack, PendingItem

POTASSIUM_DRUGS = {"furosemide", "enalapril", "lisinopril", "spironolactone"}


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
