"""
Layer 2 — Suggestion Agent
PendingItem을 받아 제안 문장 + 요청 초안 + 액션 태그를 생성한다.
모델: Claude on AWS Bedrock
"""
import json
from anthropic import AnthropicBedrock
from packs.base import PendingItem, ActionTag

MODEL = "us.anthropic.claude-sonnet-4-5-20250514-v1:0"

SYSTEM_PROMPT = """당신은 수술 후 환자 관리를 보조하는 의료 정보 도구입니다.
규칙 기반 스크리닝 결과를 받아, 의료진이 다음에 취할 행동을 간결하게 제안합니다.

제약:
- 임상적 진단이나 예후 예측을 하지 않는다.
- 검사를 "했는지 여부"만 판단한다. 결과값의 임상적 의미를 해석하지 않는다.
- 제안은 한 문장, 요청 초안은 EMR에 붙여넣을 수 있는 간결한 텍스트로.

출력 형식 (JSON):
{
  "suggestion_text": "한 문장 제안",
  "request_draft": "요청 초안 텍스트",
  "action_tag": "<액션 태그 — 팀 확정 후 채움>"
}"""


def _build_user_prompt(item: PendingItem) -> str:
    return f"""촉발 사건: {item.trigger_event}
기대 검사: {item.expected_test}
감시 창: {item.window_hours}시간
경과 시간: {item.hours_elapsed:.0f}시간
적용 규칙: {item.applied_rule}
팩 ID: {item.pack_id}

위 정보를 바탕으로 제안 문장, 요청 초안, 액션 태그를 JSON으로 반환하세요."""


def run(item: PendingItem, client: anthropic.Anthropic) -> PendingItem:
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
    # action_tag는 팀 확정 후 ActionTag enum에 추가 예정
    return item


class SuggestionAgent:
    def __init__(self, api_key: str | None = None):
        self.client = anthropic.Anthropic(api_key=api_key)

    def process(self, items: list[PendingItem]) -> list[PendingItem]:
        return [run(item, self.client) for item in items]
