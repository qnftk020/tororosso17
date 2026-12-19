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
