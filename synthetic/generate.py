"""
합성 데이터 생성기 — 데모용. 실제 환자 데이터를 사용하지 않는다.
두 DataFrame을 반환한다:
  r1_df: R1 (트로포닌) 팩 평가용
  r2_df: R2 (크레아티닌) 팩 평가용
"""

import numpy as np
import pandas as pd

RNG = np.random.default_rng(42)


def _base_patients(n: int) -> pd.DataFrame:
    now = pd.Timestamp.now()
    return pd.DataFrame({
        "patient_id": [f"P{i:04d}" for i in range(n)],
        "age": RNG.integers(40, 90, n),
        "asa_class": RNG.choice([1, 2, 3, 4], n, p=[0.15, 0.40, 0.35, 0.10]),
        "emergency_surgery": RNG.random(n) < 0.12,
        "ward": RNG.choice(["외과 1병동", "외과 2병동", "정형외과 병동"], n),
    })


def make_r1(n: int = 120) -> pd.DataFrame:
    df = _base_patients(n)
    now = pd.Timestamp.now()

    # 수술실 퇴실 시각: 0~72시간 전
    exit_hours_ago = RNG.uniform(0, 72, n)
    df["or_exit_time"] = now - pd.to_timedelta(exit_hours_ago, unit="h")

    # ICU 입실: 15%
    df["icu_admission"] = RNG.random(n) < 0.15

    # 트로포닌 측정: 65세 이상 비-ICU 중 6%만 측정 (INSPIRE R1 기저값 반영)
    eligible = (df["age"] >= 65) & (~df["icu_admission"])
    measured = RNG.random(n) < 0.06
    df["troponin_time"] = pd.NaT
    df.loc[eligible & measured, "troponin_time"] = (
        df.loc[eligible & measured, "or_exit_time"]
        + pd.to_timedelta(RNG.uniform(6, 36, (eligible & measured).sum()), unit="h")
    )

    return df


def make_r2(n: int = 150) -> pd.DataFrame:
    drugs = ["ketorolac", "ibuprofen", "vancomycin", "furosemide"]
    df = _base_patients(n)
    now = pd.Timestamp.now()

    df["drug_name"] = RNG.choice(drugs, n, p=[0.30, 0.15, 0.30, 0.25])
    drug_hours_ago = RNG.uniform(0, 72, n)
    df["drug_time"] = now - pd.to_timedelta(drug_hours_ago, unit="h")
    df["dialysis"] = RNG.random(n) < 0.05

    # 크레아티닌 측정: 30.5% (INSPIRE R2)
    measured = RNG.random(n) < 0.305
    df["creatinine_time"] = pd.NaT
    df.loc[measured, "creatinine_time"] = (
        df.loc[measured, "drug_time"]
        + pd.to_timedelta(RNG.uniform(4, 40, measured.sum()), unit="h")
    )

    return df


def make_r3(n: int = 120) -> pd.DataFrame:
    drugs = ["furosemide", "enalapril", "lisinopril", "spironolactone"]
    df = _base_patients(n)
    now = pd.Timestamp.now()

    df["drug_name"] = RNG.choice(drugs, n, p=[0.35, 0.25, 0.25, 0.15])
    drug_hours_ago = RNG.uniform(0, 72, n)
    df["drug_time"] = now - pd.to_timedelta(drug_hours_ago, unit="h")
    df["dialysis"] = RNG.random(n) < 0.03

    # 칼륨 측정: Uijtendaal 2011 — 입원 중 33~44%가 한 번도 미측정
    measured = RNG.random(n) < 0.60
    df["potassium_time"] = pd.NaT
    df.loc[measured, "potassium_time"] = (
        df.loc[measured, "drug_time"]
        + pd.to_timedelta(RNG.uniform(4, 48, measured.sum()), unit="h")
    )

    return df


def make_r3_preop(n: int = 80) -> pd.DataFrame:
    """Pre-op: 수술 예정 환자. 현재 R3 약물 복용 중 여부 포함."""
    drugs = ["furosemide", "enalapril", "lisinopril", "spironolactone"]
    df = _base_patients(n)
    now = pd.Timestamp.now()

    surgery_hours = RNG.uniform(1, 48, n)
    df["surgery_scheduled_time"] = now + pd.to_timedelta(surgery_hours, unit="h")
    df["surgery_type"] = RNG.choice(["대장절제술", "담낭절제술", "위절제술", "척추고정술"], n)

    has_drug = RNG.random(n) < 0.60
    df["pre_med"] = None
    df.loc[has_drug, "pre_med"] = RNG.choice(drugs, int(has_drug.sum()), p=[0.35, 0.25, 0.25, 0.15])
    df["dialysis"] = RNG.random(n) < 0.03

    return df


def make_r3_postop(n: int = 80) -> pd.DataFrame:
    """Post-op: 수술 후 환자. 칼륨 측정값 + 수술 후 신규 약물 포함."""
    drugs = ["furosemide", "enalapril", "lisinopril", "spironolactone"]
    df = _base_patients(n)
    now = pd.Timestamp.now()

    exit_hours_ago = RNG.uniform(6, 72, n)
    df["or_exit_time"] = now - pd.to_timedelta(exit_hours_ago, unit="h")
    df["dialysis"] = RNG.random(n) < 0.03

    measured = RNG.random(n) < 0.65
    df["potassium_measured"] = measured
    df["potassium_time"] = pd.NaT
    df["potassium_value"] = None

    categories = RNG.choice(["low", "normal", "high"], int(measured.sum()), p=[0.15, 0.70, 0.15])
    actual_values = []
    for cat in categories:
        if cat == "low":
            actual_values.append(round(float(RNG.uniform(2.8, 3.4)), 1))
        elif cat == "high":
            actual_values.append(round(float(RNG.uniform(5.6, 6.2)), 1))
        else:
            actual_values.append(round(float(RNG.uniform(3.5, 5.4)), 1))

    df.loc[measured, "potassium_value"] = actual_values
    df.loc[measured, "potassium_time"] = (
        df.loc[measured, "or_exit_time"]
        + pd.to_timedelta(RNG.uniform(4, 48, int(measured.sum())), unit="h")
    )

    new_drug = RNG.random(n) < 0.30
    df["post_op_drug"] = None
    df["post_op_drug_time"] = pd.NaT
    df.loc[new_drug, "post_op_drug"] = RNG.choice(drugs, int(new_drug.sum()), p=[0.35, 0.25, 0.25, 0.15])
    df.loc[new_drug, "post_op_drug_time"] = (
        df.loc[new_drug, "or_exit_time"]
        + pd.to_timedelta(RNG.uniform(2, 36, int(new_drug.sum())), unit="h")
    )

    return df


_R4_ELEC = {
    "potassium":  0.60,
    "sodium":     0.75,
    "calcium":    0.65,
    "magnesium":  0.60,
    "chloride":   0.70,
    "tco2":       0.65,
}


def make_r4_cabg(n: int = 80) -> pd.DataFrame:
    """R4: 관상동맥우회술(CPB 사용) 후 전해질 24h 미측정 체크용."""
    df = _base_patients(n)
    now = pd.Timestamp.now()

    cpb_off_h = RNG.uniform(2, 24, n)
    df["cpb_off_time"] = now - pd.to_timedelta(cpb_off_h, unit="h")
    df["cpb_on_time"]  = df["cpb_off_time"] - pd.to_timedelta(RNG.uniform(1, 3, n), unit="h")
    df["ward"] = RNG.choice(["심장외과 병동", "흉부외과 병동", "심혈관계 중환자실"], n,
                            p=[0.45, 0.35, 0.20])
    df["dialysis"] = RNG.random(n) < 0.03

    for col, rate in _R4_ELEC.items():
        measured = RNG.random(n) < rate
        df[f"{col}_time"] = pd.NaT
        df.loc[measured, f"{col}_time"] = (
            df.loc[measured, "cpb_off_time"]
            + pd.to_timedelta(RNG.uniform(1, 20, int(measured.sum())), unit="h")
        )
    return df


def make_r4_cabg_preop(n: int = 60) -> pd.DataFrame:
    """R4 Pre-op: 관상동맥우회술 예정 환자 — 수술 전 K+ 체크 계획용."""
    df = _base_patients(n)
    now = pd.Timestamp.now()

    df["surgery_scheduled_time"] = now + pd.to_timedelta(RNG.uniform(1, 48, n), unit="h")
    df["surgery_type"] = "관상동맥우회술"
    df["dialysis"] = RNG.random(n) < 0.03
    return df


_R4_POSTOP_ELEC = {
    # col_prefix: (measure_rate, p_low, p_high, low_range, high_range, normal_range)
    "potassium":  (0.70, 0.25, 0.15, (2.8,  3.4),  (5.6,  6.5),  (3.5,  5.4)),
    "sodium":     (0.75, 0.15, 0.05, (128,  134),   (146,  152),  (135,  145)),
    "calcium":    (0.65, 0.30, 0.05, (7.0,  8.4),   (10.6, 12.0), (8.5,  10.4)),
    "magnesium":  (0.60, 0.35, 0.03, (1.0,  1.6),   (2.6,  3.5),  (1.7,  2.5)),
    "chloride":   (0.70, 0.05, 0.15, (88,   94),    (109,  118),  (95,   108)),
    "tco2":       (0.65, 0.20, 0.05, (14,   21),    (30,   35),   (22,   29)),
}


def make_r4_cabg_postop(n: int = 80) -> pd.DataFrame:
    """R4 Post-op: CABG 후 전해질 패널 결과값 기반 추가 제안용."""
    df = _base_patients(n)
    now = pd.Timestamp.now()

    cpb_off_h = RNG.uniform(6, 48, n)
    df["cpb_off_time"] = now - pd.to_timedelta(cpb_off_h, unit="h")
    df["ward"] = RNG.choice(["심장외과 병동", "흉부외과 병동", "심혈관계 중환자실"], n,
                            p=[0.45, 0.35, 0.20])
    df["dialysis"] = RNG.random(n) < 0.03

    for col, (rate, p_low, p_high, lr, hr, nr) in _R4_POSTOP_ELEC.items():
        p_normal = round(1 - p_low - p_high, 4)
        measured = RNG.random(n) < rate
        df[f"{col}_measured"] = measured
        df[f"{col}_time"]     = pd.NaT
        df[f"{col}_value"]    = None

        cats = RNG.choice(["low", "normal", "high"], int(measured.sum()),
                          p=[p_low, p_normal, p_high])
        vals = []
        for cat in cats:
            if cat == "low":
                vals.append(round(float(RNG.uniform(*lr)), 1))
            elif cat == "high":
                vals.append(round(float(RNG.uniform(*hr)), 1))
            else:
                vals.append(round(float(RNG.uniform(*nr)), 1))

        df.loc[measured, f"{col}_value"] = vals
        df.loc[measured, f"{col}_time"]  = (
            df.loc[measured, "cpb_off_time"]
            + pd.to_timedelta(RNG.uniform(2, 20, int(measured.sum())), unit="h")
        )
    return df
