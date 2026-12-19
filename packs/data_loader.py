"""
Synthetic INSPIRE (및 INSPIRE v1.4.2 호환) CSV → 팩용 DataFrame 변환기

data_dir에 아래 파일 중 하나 이상이 있어야 한다.
  - 케이스: syn_operations.csv / cases.csv / operations.csv
  - 검사:   syn_labs.csv / labs.csv
  - 약물:   syn_medications.csv / medications.csv

시간 표현
  - 분(minutes) 정수이면 EPOCH(2020-01-01) 기준 datetime으로 변환
  - ISO datetime 문자열이면 그대로 pd.to_datetime 처리
"""

from pathlib import Path
from typing import Optional
import pandas as pd

EPOCH = pd.Timestamp("2020-01-01")

_FILE_ALIASES = {
    "cases":       ["syn_operations", "cases", "operations", "surgeries", "case"],
    "labs":        ["syn_labs", "labs", "labresults", "lab_results", "laboratory"],
    "medications": ["syn_medications", "medications", "drugs", "meds", "medication"],
}


def _mins_or_dt(series: pd.Series) -> pd.Series:
    """분 정수 또는 datetime 문자열을 pd.Timestamp Series로 변환."""
    if pd.api.types.is_numeric_dtype(series):
        return EPOCH + pd.to_timedelta(series, unit="m", errors="coerce")
    return pd.to_datetime(series, errors="coerce")


def _canonicalize_drug(name: str, candidates: list) -> str:
    low = str(name).lower()
    for d in candidates:
        if d in low:
            return d
    return low.split()[0]


def _normalize_for_pending(
    df: pd.DataFrame,
    trigger_col: str,
    measured_col: str,
    n: int = 60,
) -> pd.DataFrame:
    """
    과거 데이터를 F2(확인 필요 목록)용으로 변환.
    미측정 케이스 N개를 선택해 trigger_col을 1h~47h 전으로 선형 압축.
    """
    missed = df[df[measured_col].isna() & df[trigger_col].notna()].copy()
    if missed.empty:
        return missed
    missed = missed.nlargest(n, trigger_col).copy()

    t_min = missed[trigger_col].min()
    t_max = missed[trigger_col].max()
    now = pd.Timestamp.now()

    if t_min == t_max:
        missed[trigger_col] = now - pd.Timedelta(hours=24)
    else:
        span_in  = (t_max - t_min).total_seconds()
        span_out = 46 * 3600  # 1h ~ 47h 창
        missed[trigger_col] = missed[trigger_col].apply(
            lambda t: now
            - pd.Timedelta(hours=1)
            - pd.Timedelta(seconds=((t_max - t).total_seconds() / span_in) * span_out)
        )

    return missed.reset_index(drop=True)


class InspireDataLoader:
    """
    Synthetic INSPIRE / INSPIRE v1.4.2 → R1 / R2 / R3 팩용 DataFrame

    컬럼명이 실제 파일과 다를 경우 COL_* 딕셔너리 value를 수정.
    """

    # ── 파일별 컬럼 매핑 (내부명: 실제 CSV 컬럼명) ──────────────────────
    COL_CASES = {
        "case_id":   "subject_id",   # 환자/케이스 식별자
        "age":       "age",
        "asa":       "asa",
        "emergency": "emop",         # 응급 수술 (0/1)
        "or_exit":   "orout_time",   # 수술실 퇴실 시각 (분 or datetime)
        "ward":      "department",   # 병동/진료과
        "icu":       "icuin_time",   # ICU 입실 시각 (NaN=비입실)
        "antype":    "antype",       # 마취 종류
        "cpb_on":    "cpbon_time",   # CPB 시작 시각 (NaN=CPB 미사용)
        "cpb_off":   "cpboff_time",  # CPB 종료 시각
    }
    COL_LABS = {
        "case_id": "subject_id",
        "name":    "item_name",
        "time":    "chart_time",
    }
    COL_MEDS = {
        "case_id": "subject_id",
        "name":    "drug_name",
        "time":    "chart_time",
    }

    # ── 검사명 패턴 (대소문자 무시) ──────────────────────────────────────
    LAB_TROPONIN   = r"troponin|트로포닌|tnl|tn[-_]i"
    LAB_CREATININE = r"^creatinine$|creat\b|^cr$|크레아티닌"
    LAB_POTASSIUM  = r"^potassium$|^k$|^k\+$|칼륨"

    # ── 약물명 패턴 ────────────────────────────────────────────────────
    DRUG_NEPHROTOXIC = r"ketorolac|ibuprofen|vancomycin|furosemide"
    DRUG_POTASSIUM   = (
        r"furosemide|enalapril|lisinopril|ramipril|perindopril"
        r"|losartan|valsartan|spironolactone|amiloride|triamterene"
    )
    _NEPHRO_CANONICAL = ["ketorolac", "ibuprofen", "vancomycin", "furosemide"]
    _K_CANONICAL      = ["furosemide", "enalapril", "lisinopril", "ramipril",
                         "spironolactone", "losartan"]

    def __init__(self, data_dir: str | Path):
        self._dir = Path(data_dir)
        self._cases: Optional[pd.DataFrame] = None
        self._labs:  Optional[pd.DataFrame] = None
        self._meds:  Optional[pd.DataFrame] = None

    @classmethod
    def available(cls, data_dir: str | Path) -> bool:
        return any(Path(data_dir).glob("*.csv"))

    # ── 파일 탐색 ────────────────────────────────────────────────────
    def _find_file(self, table_key: str) -> Path:
        for alias in _FILE_ALIASES[table_key]:
            for p in self._dir.glob(f"{alias}*.csv"):
                return p
            for p in self._dir.glob(f"*{alias}*.csv"):
                return p
        found = [f.name for f in self._dir.glob("*.csv")]
        raise FileNotFoundError(
            f"'{table_key}' 파일을 찾을 수 없음. data/ 내 CSV: {found}"
        )

    # ── 테이블 로딩 ──────────────────────────────────────────────────
    def _load_cases(self) -> pd.DataFrame:
        if self._cases is not None:
            return self._cases
        df = pd.read_csv(self._find_file("cases"), low_memory=False)
        inv = {v: k for k, v in self.COL_CASES.items()}
        # rename 대상 컬럼의 목표 이름이 이미 다른 컬럼으로 존재하면 먼저 제거
        for src, dst in inv.items():
            if src != dst and src in df.columns and dst in df.columns:
                df = df.drop(columns=[dst])
        df = df.rename(columns={c: inv[c] for c in df.columns if c in inv})

        df["or_exit"] = _mins_or_dt(df["or_exit"])
        df["age"]     = pd.to_numeric(df.get("age"), errors="coerce").fillna(0).astype(int)
        df["asa"]     = pd.to_numeric(df.get("asa", 1), errors="coerce").fillna(1).astype(int)
        df["emergency"] = df.get(
            "emergency", pd.Series(False, index=df.index)
        ).fillna(0).astype(bool)

        # ICU: icuin_time 컬럼이 있으면 notna()로 판정, 없으면 False
        if "icu" in df.columns:
            df["icu"] = df["icu"].notna()
        else:
            df["icu"] = False

        for col in ("cpb_on", "cpb_off"):
            if col in df.columns:
                df[col] = _mins_or_dt(df[col])
            else:
                df[col] = pd.NaT

        df["ward"] = df.get("ward", pd.Series("외과", index=df.index)).fillna("외과")
        self._cases = df
        return df

    def _load_labs(self) -> pd.DataFrame:
        if self._labs is not None:
            return self._labs
        df = pd.read_csv(self._find_file("labs"), low_memory=False)
        inv = {v: k for k, v in self.COL_LABS.items()}
        df = df.rename(columns={c: inv[c] for c in df.columns if c in inv})
        df["time"] = _mins_or_dt(df["time"])
        self._labs = df
        return df

    def _load_meds(self) -> pd.DataFrame:
        if self._meds is not None:
            return self._meds
        df = pd.read_csv(self._find_file("medications"), low_memory=False)
        inv = {v: k for k, v in self.COL_MEDS.items()}
        df = df.rename(columns={c: inv[c] for c in df.columns if c in inv})
        df["time"] = _mins_or_dt(df["time"])
        self._meds = df
        return df

    # ── 헬퍼 ─────────────────────────────────────────────────────────
    def _first_lab_in_window(
        self,
        trigger_map: dict,          # {case_id: trigger_datetime}
        pattern: str,
        window_hours: int,
    ) -> pd.Series:
        """
        각 case_id의 trigger 이후 window_hours 안에 첫 패턴 매칭 검사 시각 반환.
        결과: index=case_id인 Series (없으면 NaT).
        """
        labs = self._load_labs()
        mask = labs["name"].str.contains(pattern, case=False, regex=True, na=False)
        filtered = labs[mask & labs["case_id"].isin(trigger_map)].copy()
        if filtered.empty:
            return pd.Series(dtype="datetime64[ns]")
        filtered["trigger"] = filtered["case_id"].map(trigger_map)
        window = pd.Timedelta(hours=window_hours)
        in_win = filtered[
            (filtered["time"] > filtered["trigger"])
            & (filtered["time"] <= filtered["trigger"] + window)
        ]
        return in_win.groupby("case_id")["time"].min()

    def _first_med_time(self, pattern: str, canonical: list) -> pd.DataFrame:
        """패턴 매칭 약물의 case_id별 첫 투여 (없으면 빈 DataFrame)."""
        meds = self._load_meds()
        mask = meds["name"].str.contains(pattern, case=False, regex=True, na=False)
        filtered = meds[mask & meds["time"].notna()].copy()
        if filtered.empty:
            return pd.DataFrame(columns=["case_id", "drug_name", "drug_time"])
        filtered["drug_name"] = filtered["name"].apply(
            lambda n: _canonicalize_drug(n, canonical)
        )
        return (
            filtered.sort_values("time")
            .drop_duplicates("case_id", keep="first")
            [["case_id", "drug_name", "time"]]
            .rename(columns={"time": "drug_time"})
        )

    # ── 팩용 DataFrame ────────────────────────────────────────────────
    def get_r1_df(self, for_pending: bool = False) -> pd.DataFrame:
        """R1: 65세 이상 비-ICU 수술 케이스 + 트로포닌 48h 측정 여부"""
        cases = self._load_cases()
        eligible = cases[
            (cases["age"] >= 65)
            & (cases["icu"] == False)
            & cases["or_exit"].notna()
        ].copy()

        trigger_map = dict(zip(eligible["case_id"], eligible["or_exit"]))
        trop = self._first_lab_in_window(trigger_map, self.LAB_TROPONIN, 48)
        trop_dict = trop.to_dict() if not trop.empty else {}

        result = pd.DataFrame({
            "patient_id":        eligible["case_id"].astype(str),
            "age":               eligible["age"],
            "asa_class":         eligible["asa"],
            "emergency_surgery": eligible["emergency"],
            "ward":              eligible["ward"],
            "or_exit_time":      eligible["or_exit"],
            "icu_admission":     eligible["icu"],
            "troponin_time":     eligible["case_id"].map(trop_dict),
        }).reset_index(drop=True)

        if for_pending:
            result = _normalize_for_pending(result, "or_exit_time", "troponin_time")
        return result

    def get_r2_df(self, for_pending: bool = False) -> pd.DataFrame:
        """R2: 신독성 약물 첫 투여 + 크레아티닌 48h 측정 여부"""
        cases = self._load_cases()
        med_df = self._first_med_time(self.DRUG_NEPHROTOXIC, self._NEPHRO_CANONICAL)
        if med_df.empty:
            return pd.DataFrame(columns=[
                "patient_id", "age", "asa_class", "emergency_surgery",
                "ward", "drug_name", "drug_time", "dialysis", "creatinine_time"
            ])

        merged = med_df.merge(
            cases[["case_id", "age", "asa", "emergency"]],
            on="case_id", how="left"
        ).rename(columns={"asa": "asa_class", "emergency": "emergency_surgery"})
        merged["asa_class"] = merged["asa_class"].fillna(1).astype(int)
        merged["emergency_surgery"] = merged["emergency_surgery"].fillna(False).astype(bool)

        trigger_map = dict(zip(merged["case_id"], merged["drug_time"]))
        cr = self._first_lab_in_window(trigger_map, self.LAB_CREATININE, 48)
        merged["creatinine_time"] = merged["case_id"].map(cr.to_dict() if not cr.empty else {})
        merged["dialysis"] = False
        merged["patient_id"] = merged["case_id"].astype(str)
        merged["ward"] = "외과"

        result = merged[[
            "patient_id", "age", "asa_class", "emergency_surgery",
            "ward", "drug_name", "drug_time", "dialysis", "creatinine_time"
        ]].reset_index(drop=True)

        if for_pending:
            result = _normalize_for_pending(result, "drug_time", "creatinine_time")
        return result

    def get_r3_df(self, for_pending: bool = False) -> pd.DataFrame:
        """R3: 칼륨 영향 약물 첫 투여 + 칼륨 72h 측정 여부"""
        cases = self._load_cases()
        med_df = self._first_med_time(self.DRUG_POTASSIUM, self._K_CANONICAL)
        if med_df.empty:
            return pd.DataFrame(columns=[
                "patient_id", "age", "asa_class", "emergency_surgery",
                "ward", "drug_name", "drug_time", "dialysis", "potassium_time"
            ])

        merged = med_df.merge(
            cases[["case_id", "age", "asa", "emergency"]],
            on="case_id", how="left"
        ).rename(columns={"asa": "asa_class", "emergency": "emergency_surgery"})
        merged["asa_class"] = merged["asa_class"].fillna(1).astype(int)
        merged["emergency_surgery"] = merged["emergency_surgery"].fillna(False).astype(bool)

        trigger_map = dict(zip(merged["case_id"], merged["drug_time"]))
        k = self._first_lab_in_window(trigger_map, self.LAB_POTASSIUM, 72)
        merged["potassium_time"] = merged["case_id"].map(k.to_dict() if not k.empty else {})
        merged["dialysis"] = False
        merged["patient_id"] = merged["case_id"].astype(str)
        merged["ward"] = "외과"

        result = merged[[
            "patient_id", "age", "asa_class", "emergency_surgery",
            "ward", "drug_name", "drug_time", "dialysis", "potassium_time"
        ]].reset_index(drop=True)

        if for_pending:
            result = _normalize_for_pending(result, "drug_time", "potassium_time")
        return result

    def get_r4_df(self, for_pending: bool = False) -> pd.DataFrame:
        """R4: CPB 사용 수술 후 칼륨 24h 측정 여부"""
        cases = self._load_cases()
        eligible = cases[cases["cpb_off"].notna()].copy()

        if eligible.empty:
            return pd.DataFrame(columns=[
                "patient_id", "age", "asa_class", "emergency_surgery",
                "ward", "cpb_on_time", "cpb_off_time", "dialysis", "potassium_time"
            ])

        eligible = eligible.rename(columns={"asa": "asa_class", "emergency": "emergency_surgery"})
        eligible["asa_class"] = eligible["asa_class"].fillna(1).astype(int)
        eligible["emergency_surgery"] = eligible["emergency_surgery"].fillna(False).astype(bool)
        eligible["patient_id"] = eligible["case_id"].astype(str)
        eligible["dialysis"] = False

        trigger_map = dict(zip(eligible["case_id"], eligible["cpb_off"]))
        k = self._first_lab_in_window(trigger_map, self.LAB_POTASSIUM, 24)
        eligible["potassium_time"] = eligible["case_id"].map(k.to_dict() if not k.empty else {})

        result = eligible[[
            "patient_id", "age", "asa_class", "emergency_surgery",
            "ward", "cpb_on", "cpb_off", "dialysis", "potassium_time"
        ]].rename(columns={"cpb_on": "cpb_on_time", "cpb_off": "cpb_off_time"})

        if for_pending:
            result = _normalize_for_pending(result, "cpb_off_time", "potassium_time")
        return result.reset_index(drop=True)
