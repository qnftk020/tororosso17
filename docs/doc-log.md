# doc-log

| 버전 | 날짜 | 작성자 | 주요 변경 |
|------|------|--------|----------|
| V1 | 2026-12-16 | 신영환 | 최초 작성. 방향 정리 PDF → 마크다운 변환. R1·R2 팩 정의, INSPIRE 집계 수치, 제안 수준 근거 문헌 50편 중 선별 7편 포함 |
| V2 | 2026-12-19 | 신영환·Claude | 3-Layer AI 에이전트 아키텍처 추가 (Layer 1 스크리닝 · Layer 2 제안 · Layer 3 협진 라우팅). 모델 claude-opus-5-5 확정. 액션 태그·과별 라우팅 조건 TBD (AIDLC 세션 예정). 합성 데이터 생성기 스코프 제외. F4 화면 Layer 2·3 연동 반영 |
| — | 2026-12-19 | 신영환·Claude | DEMO_PLAN.md 작성. EMR HTML 목업 위 플러그인 패널 형태 확정. FastAPI 백엔드 + HTML/JS 프론트엔드 구조. 세션1·2 작업 목록 및 데모 시나리오 8장면 정의 |
| V3 | 2026-12-19 | 신영환·Claude | R3(칼륨 영향 약물 후 칼륨) 후보 → 구현된 팩으로 이동. 약물 목록(furosemide·enalapril·lisinopril·spironolactone), 감시 창 72시간 반영. 아키텍처 FastAPI + HTML/JS로 업데이트. Layer 3 라우팅 테이블에 R3 추가(TBD). AIDLC 순서 R3 → R1 → R2로 명시. INSPIRE R3 집계 미완 표기 |
| — | 2026-12-19 | 신영환·Claude | INSPIRE DataLoader 구현 (packs/data_loader.py). data/ 폴더에 INSPIRE CSV 배치 시 실제 데이터로 자동 전환. R3 합성 데이터(make_r3) 추가. F2·F5 화면 DataLoader 연동 완료. |
| V4 | 2026-12-19 | 신영환·Claude | 유저 보이스 반영 — reactive → proactive 방향 전환. Pre-op(수술 전 계획 수립) / Post-op(결과값·약물 변화 기반 추가 제안) 2단계 구조 도입. 오늘 범위 R3(칼륨)에 집중. F2·F5 화면 보류. 향후 로드맵에 예측 도입 메모. |
