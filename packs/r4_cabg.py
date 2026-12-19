import pandas as pd
from packs.base import BasePack, PendingItem

ELECTROLYTES = {
    "K":    {"col": "potassium",  "unit": "mmol/L", "low": 3.5,   "high": 5.5,   "ko": "칼륨"},
    "Na":   {"col": "sodium",     "unit": "mmol/L", "low": 135.0, "high": 145.0, "ko": "나트륨"},
    "Ca":   {"col": "calcium",    "unit": "mg/dL",  "low": 8.5,   "high": 10.5,  "ko": "칼슘"},
    "Mg":   {"col": "magnesium",  "unit": "mg/dL",  "low": 1.7,   "high": 2.5,   "ko": "마그네슘"},
    "Cl":   {"col": "chloride",   "unit": "mmol/L", "low": 95.0,  "high": 108.0, "ko": "염소"},
    "tCO2": {"col": "tco2",       "unit": "mmol/L", "low": 22.0,  "high": 29.0,  "ko": "총이산화탄소"},
}


class R4CABGPack(BasePack):
    pack_id = "R4"
    name = "관상동맥우회술 후 전해질 패널"
    trigger_description = "CPB(체외순환) 종료 후 전해질(K/Na/Ca/Mg/Cl/tCO2) 24h 미측정"
    expected_test = "전해질 패널"
    window_hours = 24

    def evaluate(self, df: pd.DataFrame) -> list[PendingItem]:
        """Pre-op / 미측정 감지: CPB 종료 후 24h 내 전해질별 미측정 항목 반환."""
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

            for ename, einfo in ELECTROLYTES.items():
                time_col = f"{einfo['col']}_time"
                if time_col in df.columns and pd.notna(row.get(time_col)):
                    continue
                items.append(PendingItem(
                    patient_id=str(row["patient_id"]),
                    pack_id=self.pack_id,
                    trigger_event="CPB 종료",
                    trigger_time=row["cpb_off_time"],
                    expected_test=einfo["ko"],
                    window_hours=self.window_hours,
                    hours_elapsed=elapsed,
                    applied_rule=f"CABG 후 24h 내 {einfo['ko']} 측정 — 전해질 모니터링",
                    electrolyte_name=ename,
                    electrolyte_unit=einfo["unit"],
                ))

        return items

    def evaluate_postop(self, df: pd.DataFrame) -> list[PendingItem]:
        """Post-op: 전해질 측정값이 정상 범위 이탈 시 항목 생성."""
        now = pd.Timestamp.now()
        items = []

        eligible = df[df["dialysis"] == False].copy()

        for _, row in eligible.iterrows():
            for ename, einfo in ELECTROLYTES.items():
                val_col  = f"{einfo['col']}_value"
                time_col = f"{einfo['col']}_time"
                if val_col not in df.columns:
                    continue
                raw = row.get(val_col)
                if raw is None or pd.isna(raw):
                    continue
                val = float(raw)
                if einfo["low"] <= val <= einfo["high"]:
                    continue

                direction = "고" if val > einfo["high"] else "저"
                t_ref = row.get(time_col)
                t_ref = t_ref if (t_ref is not None and pd.notna(t_ref)) else pd.Timestamp.now()
                elapsed = (now - t_ref).total_seconds() / 3600

                items.append(PendingItem(
                    patient_id=str(row["patient_id"]),
                    pack_id=self.pack_id,
                    trigger_event=f"{einfo['ko']} {val} {einfo['unit']} ({direction}{einfo['ko']})",
                    trigger_time=t_ref,
                    expected_test=f"{einfo['ko']} 반복 측정",
                    window_hours=24,
                    hours_elapsed=elapsed,
                    applied_rule=f"{einfo['ko']} {val} {einfo['unit']} — 범위 이탈 ({direction}{einfo['ko']}), 반복 측정 필요",
                    electrolyte_name=ename,
                    electrolyte_value=val,
                    electrolyte_unit=einfo["unit"],
                    potassium_value=val if ename == "K" else None,
                ))

        return items

    def compute_rate(self, df: pd.DataFrame) -> dict:
        eligible = df[
            df["cpb_off_time"].notna()
            & (df["dialysis"] == False)
        ]
        total = len(eligible)
        rates = {}
        for ename, einfo in ELECTROLYTES.items():
            time_col = f"{einfo['col']}_time"
            measured = int(eligible[time_col].notna().sum()) if time_col in eligible.columns else 0
            missing = total - measured
            rates[ename] = {
                "measured": measured,
                "missing": missing,
                "missing_rate": round(missing / total, 4) if total else 0.0,
            }
        return {
            "pack_id": self.pack_id,
            "name": self.name,
            "total": total,
            "electrolytes": rates,
        }
