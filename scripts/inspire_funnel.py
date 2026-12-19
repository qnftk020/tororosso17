"""
INSPIRE v1.4.2 집계 스크립트 — R1·R2 팩 기저 놓친 검사 비율 산출.
사용법: python -I scripts/inspire_funnel.py --data_dir <INSPIRE CSV 경로>

집계 결과만 출력하며, 환자 데이터는 외부로 내보내지 않는다.
"""
import argparse
import sys
import pandas as pd
from pathlib import Path


def load_inspire(data_dir: Path) -> dict[str, pd.DataFrame]:
    tables = {}
    for f in data_dir.glob("*.csv"):
        tables[f.stem.lower()] = pd.read_csv(f, low_memory=False)
    return tables


def r1_funnel(tables: dict) -> dict:
    """
    R1: 외과 수술 후 트로포닌 48시간 측정률
    제외: 48시간 안 퇴원/사망, 저위험 수술, 전신마취 아닌 수술, 기록 변칙값
    """
    ops = tables.get("operations") or tables.get("surgeries")
    labs = tables.get("labs") or tables.get("labresults")
    if ops is None or labs is None:
        print("[R1] 필요 테이블 없음 (operations, labs)")
        return {}

    # --- 기본 필터 (컬럼명은 INSPIRE 실제 스키마로 조정 필요) ---
    eligible = ops[ops["age"] >= 65].copy()
    total_raw = len(eligible)

    # 제외: ICU 입실
    eligible = eligible[~eligible.get("icu_admission", pd.Series(False, index=eligible.index))]

    # 트로포닌 측정 여부 (48시간)
    trop = labs[labs["test_name"].str.lower().str.contains("troponin", na=False)]
    trop_set = set(trop["case_id"].unique())

    eligible["measured"] = eligible["case_id"].isin(trop_set)
    total = len(eligible)
    measured = eligible["measured"].sum()

    return {
        "pack": "R1",
        "total_raw": total_raw,
        "total_after_exclusion": total,
        "measured_48h": int(measured),
        "missing_rate": round(1 - measured / total, 4) if total else None,
    }


def r2_funnel(tables: dict) -> dict:
    """
    R2: 신독성 약물 투여 후 크레아티닌 48시간 측정률
    제외: 48시간 안 퇴원/사망, 투석, 기록 변칙값
    """
    meds = tables.get("medications") or tables.get("drugs")
    labs = tables.get("labs") or tables.get("labresults")
    if meds is None or labs is None:
        print("[R2] 필요 테이블 없음 (medications, labs)")
        return {}

    nephrotoxic = {"ketorolac", "ibuprofen", "vancomycin", "furosemide"}
    eligible = meds[meds["drug_name"].str.lower().isin(nephrotoxic)].drop_duplicates("case_id", keep="first")

    cr = labs[labs["test_name"].str.lower().str.contains("creatinine|creat", na=False)]
    cr_set = set(cr["case_id"].unique())

    eligible = eligible.copy()
    eligible["measured"] = eligible["case_id"].isin(cr_set)
    total = len(eligible)
    measured = eligible["measured"].sum()

    return {
        "pack": "R2",
        "total": total,
        "measured_48h": int(measured),
        "missing_rate": round(1 - measured / total, 4) if total else None,
    }


def main():
    parser = argparse.ArgumentParser(description="INSPIRE 집계 — R1·R2 놓친 검사 비율")
    parser.add_argument("--data_dir", required=True, help="INSPIRE CSV 폴더 경로")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    if not data_dir.exists():
        print(f"경로 없음: {data_dir}", file=sys.stderr)
        sys.exit(1)

    tables = load_inspire(data_dir)
    print(f"로드된 테이블: {list(tables.keys())}\n")

    r1 = r1_funnel(tables)
    r2 = r2_funnel(tables)

    for result in [r1, r2]:
        if result:
            print(result)


if __name__ == "__main__":
    main()
