"""
Layer 3 — Routing Agent
Layer 2 결과를 받아 협진 필요 여부 + 라우팅 대상 과를 결정한다.
모델: Claude on AWS Bedrock
"""
import json
from anthropic import AnthropicBedrock
from packs.base import PendingItem

MODEL = "us.anthropic.claude-haiku-4-5-20251001-v1:0"

# R3 약물 계열 분류 (고칼륨 위험 vs 저칼륨 위험)
_ACE_INHIBITORS = {"enalapril", "lisinopril"}   # K+ 보존 계열 → 고칼륨 위험
_K_SPARING = {"spironolactone"}                  # K+ 보존 계열 → 고칼륨 위험
_LOOP_DIURETICS = {"furosemide"}                 # K+ 배출 계열 → 저칼륨 위험

# R3 라우팅 조건 (수치 + 약물 복합, AIDLC 세션 2026-12-19 확정)
ROUTING_RULES: dict = {
    "R3": {
        "high_k_threshold": 5.5,
        "low_k_threshold": 3.5,
        "high_k": {
            "dept": "신장내과",
            "reason": "고칼륨혈증 — 약물 유발 전해질 이상, 신기능 모니터링 필요",
        },
        "low_k_loop": {
            "drugs": list(_LOOP_DIURETICS),
            "dept": "신장내과",
            "reason": "푸로세미드 유발 저칼륨혈증 — 보충 프로토콜 및 용량 조정 필요",
        },
        "low_k_renin_aldosterone": {
            "drugs": list(_ACE_INHIBITORS | _K_SPARING),
            "dept": "내분비내과",
            "reason": "K+ 보존 약물 투여 중 저칼륨 — 기대와 반대, 레닌-알도스테론 축 이상 의심",
        },
    },
    "R4": {
        # 전해질별 라우팅 (high/low): {"dept", "reason"}
        "K":    {"high": {"dept": "흉부외과",  "reason": "CABG 후 고칼륨 — 부정맥 위험"},
                 "low":  {"dept": "순환기내과", "reason": "CABG 후 저칼륨 — 심방세동 위험"}},
        "Na":   {"high": {"dept": "신장내과",  "reason": "고나트륨혈증 — 삼투압 조절 필요"},
                 "low":  {"dept": "신장내과",  "reason": "저나트륨혈증 — 뇌부종 위험, 전해질 교정 필요"}},
        "Ca":   {"high": {"dept": "신장내과",  "reason": "고칼슘혈증 — 부갑상선 이상 가능"},
                 "low":  {"dept": "흉부외과",  "reason": "CPB 후 저칼슘 — 심근수축 저하 위험"}},
        "Mg":   {"high": {"dept": "신장내과",  "reason": "고마그네슘혈증 — 신기능 저하 가능"},
                 "low":  {"dept": "흉부외과",  "reason": "CPB 후 저마그네슘 — 부정맥 위험"}},
        "Cl":   {"high": {"dept": "흉부외과",  "reason": "과염소혈증 — 대사성산증 위험"},
                 "low":  {"dept": "흉부외과",  "reason": "저염소혈증 — 대사성알칼리증"}},
        "tCO2": {"high": {"dept": "신장내과",  "reason": "대사성알칼리증 — 호흡보상 평가 필요"},
                 "low":  {"dept": "흉부외과",  "reason": "대사성산증 — CPB 후 조직관류 저하 가능"}},
        # 하위호환용 (K 단순 수치 판단)
        "high_k_threshold": 5.5, "low_k_threshold": 3.5,
    },
    # "R1": TBD — 심장내과
    # "R2": TBD — 신장내과
}

SYSTEM_PROMPT = """당신은 수술 후 환자 관리를 보조하는 의료 정보 도구입니다.
스크리닝 결과와 제안 정보를 받아, 다른 과 협진이 필요한지 판단합니다.

제약:
- 임상적 진단이나 예후 예측을 하지 않는다.
- 아래 라우팅 규칙에 명시된 조건에만 근거해 판단한다.
- 조건이 불명확하면 needs_consult: false를 반환한다.

출력 형식 (JSON):
{
  "needs_consult": true | false,
  "consult_dept": "과 이름 또는 null",
  "routing_reason": "근거 한 줄"
}"""


_R4_RANGES = {
    "K":    (3.5,  5.5),
    "Na":   (135,  145),
    "Ca":   (8.5,  10.5),
    "Mg":   (1.7,  2.5),
    "Cl":   (95,   108),
    "tCO2": (22,   29),
}


def _route_r4_deterministic(item: PendingItem) -> dict | None:
    """전해질 실측값으로 R4 라우팅 판단. 값 없으면 None 반환."""
    ename = item.electrolyte_name
    val   = item.electrolyte_value
    if val is None and item.potassium_value is not None:
        ename, val = "K", item.potassium_value
    if ename is None or val is None:
        return None

    r    = ROUTING_RULES["R4"]
    low, high = _R4_RANGES.get(ename, (None, None))
    if low is None:
        return None

    unit = item.electrolyte_unit or ""
    if val > high:
        rule = r[ename]["high"]
        return {"needs_consult": True, "consult_dept": rule["dept"],
                "routing_reason": f"{ename} {val} {unit} — {rule['reason']}"}
    if val < low:
        rule = r[ename]["low"]
        return {"needs_consult": True, "consult_dept": rule["dept"],
                "routing_reason": f"{ename} {val} {unit} — {rule['reason']}"}
    return {"needs_consult": False, "consult_dept": None,
            "routing_reason": f"{ename} {val} {unit} — 정상 범위, 협진 불필요"}


def _route_r3_deterministic(item: PendingItem) -> dict | None:
    """K+ 실측값이 있을 때 R3 규칙 기반 판단. 없으면 None 반환(LLM 판단으로 위임)."""
    if item.potassium_value is None:
        return None

    r = ROUTING_RULES["R3"]
    k = item.potassium_value
    drug = item.trigger_drug  # None이면 약물 계열 분기 불가 (트리거 A)

    if k > r["high_k_threshold"]:
        return {
            "needs_consult": True,
            "consult_dept": r["high_k"]["dept"],
            "routing_reason": f"K+ {k} mmol/L — {r['high_k']['reason']}",
        }

    if k < r["low_k_threshold"]:
        if drug in (_ACE_INHIBITORS | _K_SPARING):
            return {
                "needs_consult": True,
                "consult_dept": r["low_k_renin_aldosterone"]["dept"],
                "routing_reason": f"K+ {k} mmol/L — {r['low_k_renin_aldosterone']['reason']}",
            }
        # 푸로세미드 또는 약물 정보 없음 → 신장내과 기본값
        return {
            "needs_consult": True,
            "consult_dept": r["low_k_loop"]["dept"],
            "routing_reason": f"K+ {k} mmol/L — {r['low_k_loop']['reason']}",
        }

    return {
        "needs_consult": False,
        "consult_dept": None,
        "routing_reason": f"K+ {k} mmol/L — 정상 범위 (3.5~5.5 mmol/L), 협진 불필요",
    }


def _build_user_prompt(item: PendingItem) -> str:
    rules_text = json.dumps(ROUTING_RULES, ensure_ascii=False, indent=2)
    k_line = f"K+ 실측값: {item.potassium_value} mmol/L" if item.potassium_value is not None else "K+ 실측값: 없음"
    return f"""팩 ID: {item.pack_id}
촉발 사건: {item.trigger_event}
기대 검사: {item.expected_test}
경과 시간: {item.hours_elapsed:.0f}시간
{k_line}
적용 규칙: {item.applied_rule}
Layer 2 제안: {item.suggestion_text or "(미생성)"}

라우팅 규칙:
{rules_text}

협진 필요 여부를 JSON으로 반환하세요."""


def run(item: PendingItem, client: AnthropicBedrock) -> PendingItem:
    """PendingItem을 받아 Layer 3 필드(needs_consult, consult_dept, routing_reason)를 채워 반환."""
    # R3 / R4: K+ 실측값이 있으면 규칙 기반으로 직접 판단 (LLM 미호출)
    if item.pack_id == "R3":
        result = _route_r3_deterministic(item)
        if result is not None:
            item.needs_consult = result["needs_consult"]
            item.consult_dept = result.get("consult_dept")
            item.routing_reason = result["routing_reason"]
            return item

    if item.pack_id == "R4":
        result = _route_r4_deterministic(item)
        if result is not None:
            item.needs_consult = result["needs_consult"]
            item.consult_dept = result.get("consult_dept")
            item.routing_reason = result["routing_reason"]
            return item

    # R1·R2 또는 K+ 미측정: LLM 판단
    if not ROUTING_RULES:
        item.needs_consult = False
        item.routing_reason = "라우팅 조건 미확정"
        return item

    response = client.messages.create(
        model=MODEL,
        max_tokens=256,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": _build_user_prompt(item)}],
    )
    raw = response.content[0].text.strip()

    if "```" in raw:
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]

    parsed = json.loads(raw)
    item.needs_consult = parsed.get("needs_consult", False)
    item.consult_dept = parsed.get("consult_dept")
    item.routing_reason = parsed.get("routing_reason")
    return item


class RoutingAgent:
    def __init__(self):
        self.client = AnthropicBedrock()

    def process(self, items: list[PendingItem]) -> list[PendingItem]:
        return [run(item, self.client) for item in items]
