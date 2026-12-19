"""
Layer 3 — Routing Agent
Layer 2 결과를 받아 협진 필요 여부 + 라우팅 대상 과를 결정한다.
모델: claude-opus-5-5

라우팅 조건: AIDLC 세션을 통해 팀과 확정 예정 (TODO)
"""
import json
import anthropic
from packs.base import PendingItem

MODEL = "claude-opus-5-5"

# TODO: AIDLC 세션 완료 후 각 팩별 라우팅 조건을 여기에 채운다.
# 형식: { pack_id: { dept: str, trigger_condition: str } }
ROUTING_RULES: dict = {
    # "R1": {"dept": "심장내과", "trigger_condition": "TBD"},
    # "R2": {"dept": "신장내과", "trigger_condition": "TBD"},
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


def _build_user_prompt(item: PendingItem) -> str:
    rules_text = json.dumps(ROUTING_RULES, ensure_ascii=False, indent=2)
    return f"""팩 ID: {item.pack_id}
촉발 사건: {item.trigger_event}
기대 검사: {item.expected_test}
경과 시간: {item.hours_elapsed:.0f}시간
적용 규칙: {item.applied_rule}
Layer 2 제안: {item.suggestion_text or "(미생성)"}

라우팅 규칙:
{rules_text}

협진 필요 여부를 JSON으로 반환하세요."""


def run(item: PendingItem, client: anthropic.Anthropic) -> PendingItem:
    """PendingItem을 받아 Layer 3 필드(needs_consult, consult_dept, routing_reason)를 채워 반환."""
    if not ROUTING_RULES:
        # 라우팅 조건 미확정 시 기본값
        item.needs_consult = False
        item.routing_reason = "라우팅 조건 미확정 (AIDLC 세션 필요)"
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
    def __init__(self, api_key: str | None = None):
        self.client = anthropic.Anthropic(api_key=api_key)

    def process(self, items: list[PendingItem]) -> list[PendingItem]:
        return [run(item, self.client) for item in items]
