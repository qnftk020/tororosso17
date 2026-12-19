"""
INSPIRE v1.4.2 CSV → 팩용 DataFrame 변환기

data_dir에 cases.csv(또는 operations.csv), labs.csv, medications.csv가 있어야 한다.
실제 파일의 컬럼명이 다르면 COL_CASES / COL_LABS / COL_MEDS 딕셔너리의 value를 수정하면 된다.
"""

from pathlib import Path
from typing import Optional
import pandas as pd


# ── 파일명 후보 (우선순위 순) ──────────────────────────────────────────────
_FILE_ALIASES = {
    "cases":       ["cases", "operations", "surgeries", "case"],
    "labs":        ["labs", "labresults", "lab_results", "laboratory"],
    "medications": ["medications", "drugs", "meds", "medication"],
}


def _get_col(df: pd.DataFrame, col: str, default) -> pd.Series:
    return df[col] if col in df.columns else pd.Series(default, index=df.index)


def _canonicalize_drug(name: str, candidates: list[str]) -> str:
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
    과거 INSPIRE 데이터를 F2(확인 필요 목록)용으로 변환.
    미측정 케이스의 trigger_col을 최근 48시간 안으로 시프트.
    """
    missed = df[df[measured_col].isna() & df[trigger_col].notna()].copy()
    if missed.empty:
        return missed
    missed = missed.nlargest(n, trigger_col)
    latest = missed[trigger_col].max()
    shift = pd.Timestamp.now() - latest - pd.Timedelta(hours=1)
    missed = missed.copy()
    missed[trigger_col] = missed[trigger_col] + shift
    return missed.reset_index(drop=True)


class InspireDataLoader:
    """
    INSPIRE v1.4.2 → R1 / R2 / R3 팩용 DataFrame

    컬럼명이 맞지 않으면 COL_* 딕셔너리의 value(오른쪽)를 실제 CSV 컬럼명으로 교체한다.
    """

    # ── INSPIRE 컬럼명 → 내부 이름 ───────────────────────────────────────
    COL_CASES = {
        "case_id":   "caseid",        # 케이스 고유 ID
        "age":       "age",           # 나이
        "asa":       "asa",           # ASA 분류
        "emergency": "emop",          # 응급 수술 (0/1)
        "or_exit":   "caseend_dt",    # 수술실 퇴실 시각
        "ward":      "department",    # 병동/진료과
        "icu":       "icu_type",      # ICU 입실 여부 (없으면 False)
    }
    COL_LABS = {
        "case_id": "caseid",
        "name":    "name",
        "time":    "dt",
    }
    COL_MEDS = {
        "case_id": "caseid",
        "name":    "name",
        "time":    "dt",
    }

    # ── 검사명 정규식 (대소문자 무시) ─────────────────────────────────────
    LAB_TROPONIN   = r"troponin|트로포닌|tnl|tn[-_]i"
    LAB_CREATININE = r"creatinine|creat\b|^cr$|크레아티닌"
    LAB_POTASSIUM  = r"^k$|^k\+$|potassium|칼륨"

    # ── 약물명 정규식 ──────────────────────────────────────────────────────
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

    # ── 파일 탐색 ──────────────────────────────────────────────────────────

    def _find_file(self, table_key: str) -> Path:
        for alias in _FILE_ALIASES[table_key]:
            for p in self._dir.glob(f"{alias}*.csv"):
                return p
        found = list(self._dir.glob("*.csv"))
        raise FileNotFoundError(
            f"'{table_key}' 파일을 찾을 수 없음. "
            f"data/ 내 CSV: {[f.name for f in found]}"
        )

    # ── 테이블 로딩 ────────────────────────────────────────────────────────

    def _load_cases(self) -> pd.DataFrame:
        if self._cases is not None:
            return self._cases
        df = pd.read_csv(self._find_file("cases"), low_memory=False)
        inv = {v: k for k, v in self.COL_CASES.items()}
        df = df.rename(columns={c: inv[c] for c in df.columns if c in inv})

        df["or_exit"] = pd.to_datetime(df.get("or_exit"), errors="coerce")
        df["age"] = pd.to_numeric(df.get("age"), errors="coerce").fillna(0).astype(int)
        df["asa"] = pd.to_numeric(df.get("asa", 1), errors="coerce").fillna(1).astype(int)
        df["emergency"] = df.get("emergency", pd.Series(False, index=df.index)).astype(bool)

        if "icu" in df.columns:
            df["icu"] = df["icu"].fillna(0).astype(bool)
        else:
            df["icu"] = False

        if "ward" not in df.columns:
            df["ward"] = "외과"

        self._cases = df
        return df

    def _load_labs(self) -> pd.DataFrame:
        if self._labs is not None:
            return self._labs
        df = pd.read_csv(self._find_file("labs"), low_memory=False)
        inv = {v: k for k, v in self.COL_LABS.items()}
        df = df.rename(columns={c: inv[c] for c in df.columns if c in inv})
        df["time"] = pd.to_datetime(df["time"], errors="coerce")
        self._labs = df
        return df

    def _load_meds(self) -> pd.DataFrame:
        if self._meds is not None:
            return self._meds
        df = pd.read_csv(self._find_file("medications"), low_memory=False)
        inv = {v: k for k, v in self.COL_MEDS.items()}
        df = df.rename(columns={c: inv[c] for c in df.columns if c in inv})
        df["time"] = pd.to_datetime(df["time"], errors="coerce")
        self._meds = df
        return df

    # ── 헬퍼 ──────────────────────────────────────────────────────────────

    def _first_lab_time(self, case_ids, pattern: str) -> pd.Series:
        """case_id별 첫 패턴 매칭 검사 시각"""
        labs = self._load_labs()
        mask = labs["name"].str.contains(pattern, case=False, regex=True, na=False)
        filtered = labs[mask & labs["case_id"].isin(set(case_ids))]
        return filtered.groupby("case_id")["time"].min()

    def _first_med_time(self, pattern: str, canonical: list[str]) -> pd.DataFrame:
        """패턴 매칭 약물의 첫 투여 (case_id별)"""
        meds = self._load_meds()
        mask = meds["name"].str.contains(pattern, case=False, regex=True, na=False)
        filtered = meds[mask & meds["time"].notna()].copy()
        filtered["drug_name"] = filtered["name"].apply(
            lambda n: _canonicalize_drug(n, canonical)
        )
        return (
            filtered.sort_values("time")
            .drop_duplicates("case_id", keep="first")
            [["case_id", "drug_name", "time"]]
            .rename(columns={"time": "drug_time"})
        )

    # ── 팩용 DataFrame ─────────────────────────────────────────────────────

    def get_r1_df(self, for_pending: bool = False) -> pd.DataFrame:
        """R1: 65세 이상 비-ICU 수술 케이스 + 트로포닌 측정 여부"""
        cases = self._load_cases()
        eligible = cases[
            (cases["age"] >= 65)
            & (cases["icu"] == False)
            & cases["or_exit"].notna()
        ].copy()

        trop = self._first_lab_time(eligible["case_id"], self.LAB_TROPONIN)
        eligible["troponin_time"] = eligible["case_id"].map(trop)

        result = pd.DataFrame({
            "patient_id":        eligible["case_id"].astype(str),
            "age":               eligible["age"],
            "asa_class":         eligible["asa"],
            "emergency_surgery": eligible["emergency"],
            "ward":              eligible["ward"],
            "or_exit_time":      eligible["or_exit"],
            "icu_admission":     eligible["icu"],
            "troponin_time":     eligible["troponin_time"],
        }).reset_index(drop=True)

        if for_pending:
            result = _normalize_for_pending(result, "or_exit_time", "troponin_time")
        return result

    def get_r2_df(self, for_pending: bool = False) -> pd.DataFrame:
        """R2: 신독성 약물 첫 투여 케이스 + 크레아티닌 측정 여부"""
        cases = self._load_cases()
        med_df = self._first_med_time(self.DRUG_NEPHROTOXIC, self._NEPHRO_CANONICAL)

        merged = med_df.merge(
            cases[["case_id", "age", "asa", "emergency"]],
            on="case_id", how="left"
        ).rename(columns={"asa": "asa_class", "emergency": "emergency_surgery"})

        cr = self._first_lab_time(merged["case_id"], self.LAB_CREATININE)
        merged["creatinine_time"] = merged["case_id"].map(cr)
        merged["dialysis"] = False
        merged["patient_id"] = merged["case_id"].astype(str)
        merged["ward"] = "외과"
        merged["asa_class"] = merged["asa_class"].fillna(1).astype(int)
        merged["emergency_surgery"] = merged.get(
            "emergency_surgery", pd.Series(False, index=merged.index)
        ).fillna(False).astype(bool)

        result = merged[[
            "patient_id", "age", "asa_class", "emergency_surgery",
            "ward", "drug_name", "drug_time", "dialysis", "creatinine_time"
        ]].reset_index(drop=True)

        if for_pending:
            result = _normalize_for_pending(result, "drug_time", "creatinine_time")
        return result

    def get_r3_df(self, for_pending: bool = False) -> pd.DataFrame:
        """R3: 칼륨 영향 약물 첫 투여 케이스 + 칼륨 측정 여부"""
        cases = self._load_cases()
        med_df = self._first_med_time(self.DRUG_POTASSIUM, self._K_CANONICAL)

        merged = med_df.merge(
            cases[["case_id", "age", "asa", "emergency"]],
            on="case_id", how="left"
        ).rename(columns={"asa": "asa_class", "emergency": "emergency_surgery"})

        k = self._first_lab_time(merged["case_id"], self.LAB_POTASSIUM)
        merged["potassium_time"] = merged["case_id"].map(k)
        merged["dialysis"] = False
        merged["patient_id"] = merged["case_id"].astype(str)
        merged["ward"] = "외과"
        merged["asa_class"] = merged["asa_class"].fillna(1).astype(int)
        merged["emergency_surgery"] = merged.get(
            "emergency_surgery", pd.Series(False, index=merged.index)
        ).fillna(False).astype(bool)

        result = merged[[
            "patient_id", "age", "asa_class", "emergency_surgery",
            "ward", "drug_name", "drug_time", "dialysis", "potassium_time"
        ]].reset_index(drop=True)

        if for_pending:
            result = _normalize_for_pending(result, "drug_time", "potassium_time")
        return result
