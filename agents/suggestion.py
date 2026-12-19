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
- 제안은 한 문장, 요청 초안은 EMR에 붙여넣을 수 있는 간결한 텍스트로.

액션 태그 선택 기준 (셋 중 하나만 선택):
- consult_req  : 다른 과 협진이 필요한 경우 — 이상 수치 + 전문과 판단 필요
- monitoring   : 경과 관찰·반복 측정으로 충분한 경우 — 경계값 이탈이지만 즉각 조치 불필요
- action_needed: 즉각적 처치 고려가 필요한 경우 — 수치 이탈 폭이 크거나 임상적으로 긴급

출력 형식 (JSON):
{
  "suggestion_text": "한 문장 제안",
  "request_draft": "요청 초안 텍스트",
  "action_tag": "consult_req | monitoring | action_needed"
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
    e_line = ""
    if item.electrolyte_value is not None:
        e_line = f"전해질: {item.electrolyte_name} {item.electrolyte_value} {item.electrolyte_unit or ''}\n"
    elif item.potassium_value is not None:
        e_line = f"K+ 실측값: {item.potassium_value} mmol/L\n"
    return f"""맥락: {phase}
팩 ID: {item.pack_id}
촉발 사건: {item.trigger_event}
기대 검사: {item.expected_test}
감시 창: {item.window_hours}시간
경과 시간: {item.hours_elapsed:.0f}시간
{e_line}적용 규칙: {item.applied_rule}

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
