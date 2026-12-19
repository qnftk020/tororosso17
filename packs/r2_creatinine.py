import pandas as pd
from packs.base import BasePack, PendingItem

# R2: 신독성 약물 수술 후
# 촉발: 케토롤락, 이부프로펜, 반코마이신, 푸로세미드 첫 투여
# 우선: 65세 이상 또는 ASA 3 이상
# 기대 검사: 크레아티닌, 투여 후 48시간

NEPHROTOXIC_DRUGS = {"ketorolac", "ibuprofen", "vancomycin", "furosemide"}


class R2CreatininePack(BasePack):
    pack_id = "R2"
    name = "신독성 약물 수술 후"
    trigger_description = "케토롤락·이부프로펜·반코마이신·푸로세미드 첫 투여"
    expected_test = "크레아티닌"
    window_hours = 48

    # 필수 컬럼: patient_id, drug_name, drug_time, creatinine_time (NaT if missing)
    # 선택 컬럼: age, asa_class, dialysis

    def evaluate(self, df: pd.DataFrame) -> list[PendingItem]:
        now = pd.Timestamp.now()
        items = []

        eligible = df[
            df["drug_name"].str.lower().isin(NEPHROTOXIC_DRUGS)
            & (df["dialysis"] == False)
            & (df["drug_time"].notna())
        ].copy()

        # 환자당 첫 투여만
        eligible = eligible.sort_values("drug_time").drop_duplicates("patient_id", keep="first")

        for _, row in eligible.iterrows():
            elapsed = (now - row["drug_time"]).total_seconds() / 3600
            if elapsed > self.window_hours:
                continue
            if pd.notna(row.get("creatinine_time")):
                continue

            priority = (row.get("age", 0) >= 65) or (row.get("asa_class", 0) >= 3)
            rule_note = "65세 이상 또는 ASA 3+ 우선" if priority else "신독성 약물 첫 투여"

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
            df["drug_name"].str.lower().isin(NEPHROTOXIC_DRUGS)
            & (df["dialysis"] == False)
            & (df["drug_time"].notna())
        ].drop_duplicates("patient_id", keep="first")

        total = len(eligible)
        measured = eligible["creatinine_time"].notna().sum()
        missing = total - measured
        return {
            "pack_id": self.pack_id,
            "name": self.name,
            "total": total,
            "measured": int(measured),
            "missing": int(missing),
            "missing_rate": round(missing / total, 4) if total else 0.0,
        }
