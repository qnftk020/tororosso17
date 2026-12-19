"""
Layer 2 — Suggestion Agent
PendingItem을 받아 제안 문장 + 요청 초안 + 액션 태그를 생성한다.
모델: Claude on AWS Bedrock
"""
import json
from anthropic import AnthropicBedrock
from packs.base import PendingItem, ActionTag

MODEL = "us.anthropic.claude-haiku-4-5-20251001-v1:0"

SYSTEM_PROMPT = """당신은 수술 후 환자 관리를 보조하는 의료 정보 도구입니다.
규칙 기반 스크리닝 결과를 받아, 의료진이 다음에 취할 행동을 간결하게 제안합니다.

제약:
- 임상적 진단이나 예후 예측을 하지 않는다.
- 검사를 "했는지 여부"만 판단한다. 결과값의 임상적 의미를 해석하지 않는다.
- 제안은 한 문장, 요청 초안은 EMR에 붙여넣을 수 있는 간결한 텍스트로.

액션 태그 선택 기준:
- plan_lab   : Pre-op 맥락 — 수술 예정 환자의 수술 후 검사 계획 초안
- stat_lab   : Post-op 트리거 B — 수술 후 신규 약물 투여, K+ 아직 미측정
- repeat_lab : Post-op 트리거 A — K+ 측정 완료, 이상 범위로 반복 측정 필요
- consult_req: K+ 이상 범위이면서 협진 필요성이 명백한 경우 (신장내과·내분비내과)

출력 형식 (JSON):
{
  "suggestion_text": "한 문장 제안",
  "request_draft": "요청 초안 텍스트",
  "action_tag": "plan_lab | stat_lab | repeat_lab | consult_req"
}"""


def _infer_phase(item: PendingItem) -> str:
    """trigger_event 패턴으로 Pre-op / Post-op 맥락을 추론한다."""
    t = item.trigger_event.lower()
    if "수술 예정" in t or "복용 중" in t:
        return "pre-op"
    if "측정" in t or "신규 추가" in t:
        return "post-op"
    return "unknown"


def _build_user_prompt(item: PendingItem) -> str:
    phase = _infer_phase(item)
    k_line = f"K+ 실측값: {item.potassium_value} mmol/L\n" if item.potassium_value is not None else ""
    return f"""맥락: {phase}
팩 ID: {item.pack_id}
촉발 사건: {item.trigger_event}
기대 검사: {item.expected_test}
감시 창: {item.window_hours}시간
경과 시간: {item.hours_elapsed:.0f}시간
{k_line}적용 규칙: {item.applied_rule}

위 정보를 바탕으로 제안 문장, 요청 초안, 액션 태그를 JSON으로 반환하세요."""


def run(item: PendingItem, client: AnthropicBedrock) -> PendingItem:
    """PendingItem을 받아 Layer 2 필드(suggestion_text, request_draft, action_tag)를 채워 반환."""
    response = client.messages.create(
        model=MODEL,
        max_tokens=512,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": _build_user_prompt(item)}],
    )
    raw = response.content[0].text.strip()

    # JSON 블록 추출
    if "```" in raw:
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]

    parsed = json.loads(raw)
    item.suggestion_text = parsed.get("suggestion_text")
    item.request_draft = parsed.get("request_draft")
    tag_str = parsed.get("action_tag", "tbd")
    try:
        item.action_tag = ActionTag(tag_str)
    except ValueError:
        item.action_tag = ActionTag.TBD
    return item


class SuggestionAgent:
    def __init__(self):
        self.client = AnthropicBedrock()

    def process(self, items: list[PendingItem]) -> list[PendingItem]:
        return [run(item, self.client) for item in items]
