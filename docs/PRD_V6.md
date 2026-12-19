# 놓친 검사를 제안하는 플러그인 '아차'(가칭) PRD

> 이화 메디컬 랄프톤 · Track 2 · Tororosso17  
> 작성일 2026-12-16 · 신영환 · 문헌 확인 반영 방향 정리  
> V2 2026-12-19 · 3-Layer AI 에이전트 아키텍처 반영  
> V3 2026-12-19 · R3 팩 구현 완료 반영, FastAPI 아키텍처 반영, AIDLC 순서 R3부터  
> V4 2026-12-19 · 유저 보이스 반영 — Pre-op/Post-op 2단계 구조로 방향 전환, R3 집중  
> V5 2026-12-19 · 타겟 환자 프로필·케이스 시나리오, 타겟 유저(집도의·전공의) 섹션 추가  
> V6 2026-12-19 · 대표 임상 수술 선정 — 일차성 알도스테론증 부신절제술로 케이스 구체화, Goi 2026 반영

---

## 한 줄 정의

아차(가칭)는 EMR 옆에서 데이터를 읽기만 하는 플러그인이다. 수술 전에 환자 프로필 기반으로 수술 후 필요한 검사를 미리 계획하고, 수술 후 새로 얻은 데이터(결과값·약물 변화)로 추가 검사를 동적으로 제안한다. 오더와 판단은 의료진이 EMR에서 직접 한다. V4 범위는 R3(칼륨) 팩에 집중하며, 대표 임상 수술은 **일차성 알도스테론증의 부신절제술**이다.

---

## 타겟 환자

### 환자 프로필 조건

아차가 개입하는 환자는 다음 두 가지 조건을 모두 충족한다.

| 조건 | 기준 |
|------|------|
| **고위험 조건 (A)** | 나이 65세 이상 **또는** ASA 3 이상 |
| **칼륨 영향 약물 (B)** | 푸로세미드·에날라프릴·리시노프릴·스피로노락톤 중 하나 이상 복용 중 또는 수술 후 신규 투여 |

A + B가 동시에 성립할 때 R3 팩이 발동한다. 고위험 조건만 있거나 약물 조건만 있는 경우엔 발동하지 않는다.

### 대표 수술: 일차성 알도스테론증의 부신절제술

**선정 이유**

일차성 알도스테론증(PA) 환자는 수술 전 스피로노락톤을 복용하는 경우가 많아 R3 약물 조건(B)을 자연스럽게 충족한다. 수술로 종양을 제거하면 반대쪽 부신이 수년간 억제되어 있던 상태에서 갑자기 혼자 작동해야 하는데, 초기에는 충분한 알도스테론을 만들지 못해 K⁺ 배출이 줄고 고칼륨혈증이 발생한다(Goi 2026). 수술 후 30일 내 고칼륨혈증 발생률 약 19%(K⁺ > 5.0 mmol/L)이며, 1·3·6–12개월 추적이 권고된다.

| 항목 | 내용 |
|------|------|
| **수술명** | 복강경 부신절제술 (편측, PA 단일 선종) |
| **R3 발동 약물** | 스피로노락톤 (PA 증상 조절 목적으로 수술 전 처방) |
| **고칼륨혈증 메커니즘** | 반대쪽 부신 억제 → 수술 후 일시적 aldosterone 결핍 → K⁺ 재흡수 감소 → 혈중 K⁺ 상승 |
| **발생률** | 수술 후 30일 내 약 19% (K⁺ > 5.0 mmol/L) |
| **추적 권고** | 수술 후 1·3·6–12개월 |
| **Layer 3 라우팅** | 내분비내과 (PA 담당과) |
| **출처** | Goi 2026 |

### 대표 케이스 시나리오

**케이스 1 — Pre-op 발동 (부신절제술)**

- 환자: 56세 여성, ASA 3, 일차성 알도스테론증으로 스피로노락톤 25 mg/일 복용 중
- 수술 예정: 복강경 부신절제술 (우측 부신 선종)
- Pre-op 화면: "수술 후 72h 내 칼륨 체크 필요 — R3: 스피로노락톤 복용(PA) + 고위험 조건(ASA 3)"
- 의료진 액션: 계획 확정 → Post-op에서 baseline으로 등록됨

**케이스 2 — Post-op 트리거 A (결과값)**

- 환자: 케이스 1, 수술 후 48h K⁺ 측정: 5.3 mmol/L
- Post-op 화면: "K⁺ 5.3 — 부신절제술 후 고칼륨혈증(Goi 2026: ~19%, K⁺ > 5.0 기준). 내분비내과 협진 및 1·3·6개월 추적 계획 고려"
- 의료진 액션: 내분비내과 협진 오더 또는 외래 추적 일정 수립

**케이스 3 — Post-op 트리거 B (약물 변화)**

- 환자: 68세 남성, ASA 3, 수술 후 부종 조절 목적으로 푸로세미드 신규 투여
- Post-op 화면: "신규 푸로세미드 투여 — 72h 내 칼륨 재측정 필요"
- 의료진 액션: 담당 간호사에게 검사 오더 요청 또는 직접 오더

---

## 타겟 유저

### 주요 사용자: 집도의 / 전공의

아차의 1차 사용자는 수술 전·후 환자를 직접 관리하는 집도의와 전공의다.

| 역할 | 사용 맥락 | 아차가 주는 가치 |
|------|-----------|----------------|
| **집도의** | 수술 계획 단계에서 Pre-op 화면을 열어 팩 조건 매칭 결과를 확인하고 계획을 확정·수정한다 | 수술 후 필요한 검사를 수술 전에 미리 의식하게 함 — 수술 당일 오더 누락 감소 |
| **전공의** | 회진·인계 시 Post-op 화면을 열어 추가 제안 목록을 확인하고 EMR 오더 여부를 결정한다 | 여러 환자를 동시에 관리하는 상황에서 R3 조건에 해당하는 환자를 놓치지 않도록 지원 |

### 사용 시점

```
[수술 1–2일 전]
  집도의 → Pre-op 화면 열기
         → 팩 조건 매칭 결과 확인 (아차가 미리 계산)
         → 계획 확정 / 수정 / 제외 사유 기록

[수술 후 회진·인계]
  전공의 → Post-op 화면 열기
         → 결과값·약물 변화 기반 추가 제안 확인
         → EMR에서 직접 오더 또는 담당자에게 요청
```

### 사용하지 않는 사람

- **환자 본인**: 아차는 의료진 전용 플러그인이며 환자에게 직접 노출되지 않는다.
- **원외 의료진·보험사**: 대회 범위 내 로컬 운영 — 외부 연동 없음.

---

## V4 방향 전환 이유

V3까지는 수술 후 사건이 발생한 뒤 감시 창 안에 검사가 빠진 환자를 감지하는 reactive 구조였다. 유저 인터뷰에서 세 가지 보이스가 나왔다.

1. **수술 전 계획 수립**: 수술 후에 검사가 빠진 걸 사후에 감지하는 것보다, 수술 전에 "수술 후 어떤 검사가 필요한지"를 미리 의사결정하는 프로세스 지원이 필요하다.
2. **가설 좁히기**: 여러 팩을 동시에 다루면 구현 난이도가 높아진다. 하나의 임상 시나리오에 집중해 증명 가능한 임팩트를 먼저 만든다.
3. **예측 도입** (향후 로드맵): 시점 기반 감시 외에, 수개월 데이터 변화 트렌드 기반 예측도 고려한다. 오늘 스코프 밖.

이에 따라 아차 V4는 Pre-op → Post-op 2단계 proactive 구조로 전환한다.

---

## 두 가지 단계

| 단계 | 플러그인이 하는 일 | 의료진이 하는 일 |
|------|-------------------|-----------------|
| **Pre-op** | 환자 프로필(나이·ASA·기존 약물)을 팩 조건에 매칭해 수술 후 필요한 검사 계획 초안을 생성한다 | 계획을 확인하고 확정·수정·제외 사유 기록 중 하나를 선택한다 |
| **Post-op** | 수술 후 유입된 결과값과 약물 변화를 기반으로 추가 검사 필요 여부를 판단하고 제안 문장과 오더 초안을 만든다 | 제안을 보고 EMR에서 직접 오더하거나 담당자에게 요청한다 |

---

## R3 기반 플로우

### Pre-op 플로우

```
환자 프로필 입력
  나이 65세 이상 OR ASA 3 이상
  + 푸로세미드·에날라프릴·리시노프릴·스피로노락톤 중 하나 복용 중
    (PA 부신절제술 대상 → 스피로노락톤으로 조건 충족)
        ↓
Layer 1  — R3 조건 매칭 (기존 팩 로직, 수술 전 시점으로 적용)
        ↓
Layer 2  — 계획 초안 생성
           "수술 후 72h 내 칼륨 체크 필요 (R3: 칼륨 영향 약물 복용 + 고위험 조건)"
        ↓
Pre-op 화면  — 계획 목록 표시, 의사 확인
```

### Post-op 플로우

**트리거 A — 결과값**

```
초기 K+ 측정 결과 유입
  K+ > 5.5 mmol/L  → 반복 측정 + 신장내과 협진 제안
  K+ > 5.0 mmol/L  → (부신절제술 케이스) Goi 2026 기준 고칼륨혈증 — 내분비내과 협진 + 추적 일정 제안
  K+ < 3.5 mmol/L  → 반복 측정 + 보충 여부 확인 제안
  3.5 ≤ K+ ≤ 5.5   → 추가 제안 없음 (부신절제술 외 케이스)
        ↓
Layer 1  — 결과값 기반 추가 조건 체크
Layer 2  — 추가 제안 문장 + 오더 초안
Layer 3  — 협진 과 결정: 부신절제술(PA) → 내분비내과 / 기타 → 신장내과
Post-op 화면  — 추가 제안 목록 표시
```

**트리거 B — 약물 변화**

```
수술 후 R3 해당 약물 신규 추가됨
  → "신규 [약물명] 투여 — 72h 내 칼륨 재측정 필요"
        ↓
Layer 1  — 약물 변화 기반 R3 조건 재체크
Layer 2  — 추가 제안 문장 + 오더 초안
Post-op 화면  — 추가 제안 목록 표시
```

**Pre-op / Post-op 연결 원리**

| | Pre-op | Post-op |
|--|--------|---------|
| **트리거** | 환자 프로필 (정적) | 결과값·약물 변화 (동적) |
| **팩 발동** | 나이·ASA·약물 → 예상 | 실측값·신규 약물 → 추가 조건 |
| **출력** | 검사 계획 초안 | 계획 외 추가 제안 |

Pre-op에서 계획된 항목은 Post-op의 baseline — 계획에 없던 항목만 추가 제안으로 올라온다.

---

## 시스템 아키텍처

### 서비스 구조 (V3 유지)

```
EMR HTML 목업 (브라우저 단일 화면)
  └─ 우측 패널: 아차 플러그인 UI (HTML/JS)
        └─ fetch → FastAPI 백엔드 (:8000)
                      ├─ GET  /api/preop    → Pre-op 계획 생성 (Layer 1 + Layer 2)
                      ├─ GET  /api/pending  → Layer 1 스크리닝 (packs/)
                      ├─ POST /api/suggest  → Layer 2 SuggestionAgent (claude-opus-5-5)
                      └─ POST /api/route    → Layer 3 RoutingAgent (claude-opus-5-5)
```

### 3-Layer 처리 흐름 (V4 맥락 적용)

```
환자 프로필 or 수술 후 데이터 (DataFrame)
      │
      ▼
[Layer 1: Screening]  ← 규칙 기반, 결정론적, LLM 없음
  PackEvaluator · RateAggregator · DataLoader
  Pre-op: 팩 조건 사전 매칭
  Post-op: 결과값·약물 변화 기반 추가 조건 체크
      │
      ▼  PendingItem[]
[Layer 2: Suggestion Agent]  ← claude-opus-5-5
  Pre-op: "수술 후 언제, 어떤 검사가 필요한가" → 계획 초안
  Post-op: "추가로 어떤 검사가 필요한가" → 추가 제안
      │
      ▼  제안 문장 + 요청 초안 + 액션 태그
[Layer 3: Routing Agent]  ← claude-opus-5-5
  협진 필요 여부 → 라우팅 과 결정
    PA 부신절제술 → 내분비내과
    그 외 R3 → 신장내과
      │
      ▼
  Pre-op 화면 / Post-op 화면
```

---

## 화면 구조

| 화면 | 설명 | V3 대응 | 상태 |
|------|------|---------|------|
| **Pre-op** | 수술 전 — 팩 조건 매칭 기반 검사 계획 목록 | 신규 | 미구현 |
| **Post-op** | 수술 후 — 결과값·약물 변화 기반 추가 제안 목록 | 신규 | 미구현 |
| **확인 필요 목록 (F2)** | V3 reactive 구조 화면 | F2 | 보류 |
| **놓친 검사 비율 (F5)** | 팩별·병동별 미측정 비율 | F5 | 보류 |

---

## TBD

| 항목 | 내용 | 우선순위 |
|------|------|---------|
| K+ 경계값 (일반) | 5.5 mmol/L (고칼륨) / 3.5 mmol/L (저칼륨)을 표준 기준으로 쓸지, 팀이 별도 확정할지 | P1 |
| K+ 경계값 (부신절제술) | Goi 2026 기준 5.0 mmol/L vs 현재 R3 경계 5.5 mmol/L — 수술 유형별 경계값을 달리할지 | P1 |
| Layer 2 액션 태그 | Pre-op / Post-op 맥락별 태그 종류 (AIDLC 세션) | P1 |
| Layer 3 R3 라우팅 조건 | 내분비내과(PA 부신절제술) / 신장내과(기타) 분기 조건 확정 (AIDLC 세션) | P1 |
| Pre-op 화면 UI | 계획 확정·수정·제외 사유 기록 인터랙션 설계 | P2 |
| 부신절제술 장기 추적 | 1·3·6–12개월 외래 추적 알림을 플러그인 범위에 포함할지 | P2 |
| R1·R2 Pre-op/Post-op 확장 | 오늘 범위 밖 | 보류 |

---

## 향후 로드맵

- **예측 도입**: 시점 기반 감시 외에 수개월 데이터 변화 트렌드 기반으로 "컨디션 상 추가 검사 필요" 여부를 예측하는 기능. ML 모델 또는 통계 기반. 오늘 스코프 밖.

---

## EMR에 개입하지 않는 범위 (V3 유지)

- **읽기만 한다**: EMR이나 데이터 추출본을 읽고, EMR에 기록하거나 오더를 내지 않는다.
- **업무를 끊지 않는다**: 팝업이나 소리 알림 없이, 회진이나 인계 때 여는 목록에 모아 보여 준다.
- **근거를 함께 보여 준다**: 제안마다 촉발 조건, 적용 규칙, 판단에 쓴 값을 보여 준다.
- **진단하거나 예측하지 않는다**: 공개된 규칙으로 정해진 검사를 했는지, 추가 검사가 필요한지만 판단한다. Layer 2·3 에이전트도 같은 제약을 프롬프트 수준에서 강제한다.
- **대회에서는 로컬로만 돌린다**: 실제 환자 데이터는 쓰지 않고, 대회 제공 비식별 데이터와 합성 데이터만 쓴다.

---

## 규칙 팩 구조 (V3 유지)

### 구현된 팩

| 팩 | 촉발 사건과 우선 조건 | 기대 검사와 감시 창 | 구현 파일 |
|----|-------------------|------------------|---------|
| **R1 수술 후 심근손상** | 65세 이상 외과 수술 뒤 수술실 퇴실(ICU 미입실). 우선 조건은 ASA 3 이상 또는 응급 수술 | 트로포닌, 퇴실 뒤 48시간 | `packs/r1_troponin.py` |
| **R2 신독성 약물 수술 후** | 케토롤락·이부프로펜·반코마이신·푸로세미드 첫 투여. 우선 조건은 65세 이상 또는 ASA 3 이상 | 크레아티닌, 투여 뒤 48시간 | `packs/r2_creatinine.py` |
| **R3 칼륨 영향 약물 후 칼륨** | 푸로세미드·에날라프릴·리시노프릴·스피로노락톤 첫 투여. 우선 조건은 65세 이상 또는 ASA 3 이상 | 칼륨, 투여 뒤 72시간 | `packs/r3_potassium.py` |

---

## INSPIRE로 본 놓친 검사 비율 (V3 유지)

| 팩 | 대상 | 48시간 안 측정 | 놓친 검사 비율 | 설명되는 경우를 뺀 비율 |
|----|------|--------------|--------------|------------------------|
| R1 트로포닌 | 9,612건 | 6.0% | 94.0% | **57.3%** |
| R2 크레아티닌 | 12,242건 | 30.5% | 69.5% | **39.5%** |
| R3 칼륨 | INSPIRE 집계 필요 | — | — | — |

---

## 참고 문헌

- Lim L, Lee H, Jung CW, et al. INSPIRE, a publicly available research dataset for perioperative medicine. *Sci Data*. 2024;11(1):655.
- Goi Y, et al. Incidence and risk factors of hyperkalemia after adrenalectomy for primary aldosteronism. *[PMC]*. 2026. — 수술 후 30일 내 고칼륨혈증 ~19% (K⁺ > 5.0), 1·3·6–12개월 추적 권고
- Blecker S, et al. Interrupting providers with clinical decision support to improve care for heart failure. *Int J Med Inform*. 2019;131:103956.
- Ancker JS, et al. Effects of workload, work complexity, and repeated alerts on alert fatigue in a clinical decision support system. *BMC Med Inform Decis Mak*. 2017;17(1):36.
- Kwan JL, et al. Computerised clinical decision support systems and absolute improvements in care. *BMJ*. 2020;370:m3216.
- Li T, et al. Automated electronic alert for the care and outcomes of adults with acute kidney injury. *JAMA Netw Open*. 2024;7(1):e2351710.
- Ivers N, et al. Audit and feedback: effects on professional practice and healthcare outcomes. *Cochrane Database Syst Rev*. 2012;(6):CD000259.
- Uijtendaal EV, et al. Frequency of laboratory measurement and hyperkalaemia in hospitalised patients. *Eur J Clin Pharmacol*. 2011;67(9):933-940.
- Beeler PE, et al. Negligible impact of highly patient-specific decision support for potassium-increasing drug-drug interactions. *Swiss Med Wkly*. 2019;149:w20035.
- Cuker A, et al. ASH 2018 guidelines for management of venous thromboembolism: heparin-induced thrombocytopenia. *Blood Adv*. 2018;2(22):3360-3392.
- Callen J, et al. The safety implications of missed test results for hospitalised patients. *BMJ Qual Saf*. 2011;20(2):194-199.
- Dalal AK, et al. Impact of an automated email notification system for results of tests pending at discharge. *J Am Med Inform Assoc*. 2014;21(3):473-480.
- Dalal AK, et al. The impact of automated notification on follow-up of actionable tests pending at discharge. *J Gen Intern Med*. 2018;33(7):1043-1051.
- Matheny ME, et al. A randomized trial of electronic clinical reminders to improve medication laboratory monitoring. *J Am Med Inform Assoc*. 2008;15(4):424-429.
- Fischer SH, et al. Impact of health information technology interventions to improve medication laboratory monitoring for ambulatory patients. *J Am Med Inform Assoc*. 2010;17(6):631-636.
- 식약처 「인공지능 의료기기의 허가·심사 가이드라인」(2022-05-12, 2025-05-07 개정)
