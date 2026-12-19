# 놓친 검사를 제안하는 플러그인 '아차'(가칭) PRD

> 이화 메디컬 랄프톤 · Track 2 · Tororosso17  
> 작성일 2026-12-16 · 신영환 · 문헌 확인 반영 방향 정리  
> V2 2026-12-19 · 3-Layer AI 에이전트 아키텍처 반영  
> V3 2026-12-19 · R3 팩 구현 완료 반영, FastAPI 아키텍처 반영  
> V4 2026-12-19 · 유저 보이스 반영 — Pre-op/Post-op 2단계 구조로 방향 전환  
> V5 2026-12-19 · 타겟 환자 프로필·케이스, 타겟 유저 섹션 추가  
> V6 2026-12-19 · 대표 수술 PA 부신절제술로 케이스 구체화  
> V7 2026-12-19 · 대표 수술 관상동맥우회술(CABG)로 전환, R4 팩 구현

---

## 한 줄 정의

아차(가칭)는 EMR 옆에서 데이터를 읽기만 하는 플러그인이다. 수술 전에 환자 프로필 기반으로 수술 후 필요한 검사를 미리 계획하고, 수술 후 새로 얻은 데이터(결과값)로 추가 검사를 동적으로 제안한다. 오더와 판단은 의료진이 EMR에서 직접 한다. V7 범위는 **R4(관상동맥우회술 후 칼륨)** 팩에 집중한다.

---

## 타겟 환자

### 환자 프로필 조건

아차 R4가 개입하는 환자는 다음 조건을 충족한다.

| 조건 | 기준 |
|------|------|
| **수술 종류** | 관상동맥우회술(CABG) — CPB(체외순환) 사용 |
| **트리거** | CPB 종료 시각(`cpb_off_time`) not null |

CPB를 사용하지 않는 off-pump CABG는 현재 스코프 밖.

### 대표 수술: 관상동맥우회술(CABG)

**선정 이유**

CABG는 CPB를 사용하는 가장 흔한 개심 수술이며, 수술 후 K+ 모니터링이 표준 임상 프로세스다. CPB 중 대량 수혈·이뇨제·전해질 손실로 인해 수술 후 저칼륨혈증이 빈번하고, 이는 수술 후 심방세동(AF) 위험 증가와 연결된다. INSPIRE 데이터셋에 `cpbon_time`/`cpboff_time` 컬럼이 존재하고 실제 CPB 케이스가 포함되어 있어 실데이터 집계가 가능하다.

| 항목 | 내용 |
|------|------|
| **수술명** | 관상동맥우회술 (on-pump CABG) |
| **R4 트리거** | CPB 종료 시각 (`cpb_off_time`) not null |
| **칼륨 이상 메커니즘** | CPB 중 혈액희석·이뇨제·전해질 손실 → 저칼륨 / 수혈·신기능 저하 → 고칼륨 |
| **감시 창** | CPB 종료 후 24h |
| **Layer 3 라우팅** | 고칼륨 → 흉부외과 / 저칼륨 → 순환기내과 |
| **출처** | O'Brien 2024 (TIGHT K), 표준 임상 가이드라인 |

### 대표 케이스 시나리오

**케이스 1 — Pre-op 발동 (CABG 예정)**

- 환자: 65세 남성, ASA 3, 관상동맥 3혈관 질환
- 수술 예정: 관상동맥우회술 (익일 오전 8시)
- Pre-op 화면: "CPB 종료 후 24h 내 칼륨 체크 계획 필요 — R4: CABG 환자, 부정맥 예방 모니터링"
- 의료진 액션: 계획 확정 → Post-op에서 baseline으로 등록됨

**케이스 2 — Post-op 트리거 A (저칼륨)**

- 환자: 케이스 1, CPB 종료 12h 후 K+ 3.2 mmol/L (저칼륨)
- Post-op 화면: "K+ 3.2 (저칼륨) — 반복 측정 + 순환기내과 협진 고려 (부정맥 위험)"
- 의료진 액션: 보충 여부 판단 오더 또는 순환기내과 협진 요청

**케이스 3 — Post-op 트리거 A (고칼륨)**

- 환자: 70세 여성, CPB 종료 8h 후 K+ 5.8 mmol/L (고칼륨)
- Post-op 화면: "K+ 5.8 (고칼륨) — 반복 측정 + 흉부외과 협진 고려"
- 의료진 액션: 흉부외과 협진 오더

---

## 타겟 유저

### 주요 사용자: 집도의 / 전공의

| 역할 | 사용 맥락 | 아차가 주는 가치 |
|------|-----------|----------------|
| **집도의** | 수술 계획 단계에서 Pre-op 화면을 열어 CABG 예정 환자의 K+ 모니터링 계획을 확정·수정한다 | 수술 당일 오더 누락 감소 |
| **전공의** | 회진·인계 시 Post-op 화면을 열어 CPB 후 K+ 이상 환자를 확인하고 오더 여부를 결정한다 | 여러 CABG 환자 동시 관리 중 K+ 경보 누락 방지 |

### 사용 시점

```
[수술 1–2일 전]
  집도의 → Pre-op 화면
         → CABG 예정 환자 목록 확인 (아차가 미리 계산)
         → 계획 확정 / 수정 / 제외 사유 기록

[수술 후 회진·인계]
  전공의 → Post-op 화면
         → CPB 후 K+ 이상 범위 환자 확인
         → EMR에서 직접 오더 또는 담당과에 협진 요청
```

---

## V4 방향 전환 이유 (유지)

V3까지는 reactive 구조. 유저 인터뷰에서 proactive Pre-op → Post-op 2단계 구조 필요성 확인. V4부터 적용.

---

## 두 가지 단계

| 단계 | 플러그인이 하는 일 | 의료진이 하는 일 |
|------|-------------------|-----------------|
| **Pre-op** | CABG 예정 환자 프로필을 R4 조건에 매칭해 CPB 후 K+ 체크 계획 초안을 생성한다 | 계획을 확인하고 확정·수정·제외 사유 기록 중 하나를 선택한다 |
| **Post-op** | CPB 종료 후 유입된 K+ 결과값을 기반으로 추가 검사 필요 여부를 판단하고 제안 문장과 오더 초안을 만든다 | 제안을 보고 EMR에서 직접 오더하거나 담당과에 협진 요청한다 |

---

## R4 기반 플로우

### Pre-op 플로우

```
환자 프로필 입력
  수술 종류 = 관상동맥우회술 (CPB 예정)
        ↓
Layer 1  — R4 조건 매칭
        ↓
Layer 2  — 계획 초안 생성
           "CPB 종료 후 24h 내 칼륨 체크 필요 (R4: CABG 환자)"
        ↓
Pre-op 화면  — 계획 목록 표시, 의사 확인
```

### Post-op 플로우

**트리거 A — 결과값**

```
K+ 측정 결과 유입 (CPB 종료 후)
  K+ > 5.5 mmol/L  → 반복 측정 + 흉부외과 협진 제안
  K+ < 3.5 mmol/L  → 반복 측정 + 순환기내과 협진 제안
  3.5 ≤ K+ ≤ 5.5   → 추가 제안 없음
        ↓
Layer 1  — 결과값 기반 추가 조건 체크
Layer 2  — 추가 제안 문장 + 오더 초안
Layer 3  — 협진 과 결정: 고칼륨 → 흉부외과 / 저칼륨 → 순환기내과
Post-op 화면  — 추가 제안 목록 표시
```

> R3와 달리 트리거 B(약물 변화 기반)는 R4 스코프 밖 — CABG 자체가 트리거이므로 약물 변화 추가 감시 불필요.

---

## 시스템 아키텍처

### 서비스 구조

```
EMR HTML 목업 (브라우저 단일 화면)
  └─ 우측 패널: 아차 플러그인 UI (HTML/JS)
        └─ fetch → FastAPI 백엔드 (:8000)
                      ├─ GET  /api/preop    → Pre-op 계획 생성 (R4 Layer 1 + Layer 2)
                      ├─ GET  /api/pending  → Layer 1 스크리닝 (packs/)
                      ├─ POST /api/suggest  → Layer 2 SuggestionAgent (claude-opus-5-5)
                      └─ POST /api/route    → Layer 3 RoutingAgent (claude-opus-5-5)
```

### 3-Layer 처리 흐름

```
CABG 환자 프로필 or CPB 후 데이터 (DataFrame)
      │
      ▼
[Layer 1: Screening]  ← 규칙 기반, 결정론적, LLM 없음
  PackEvaluator(R4) · DataLoader(cpb_off_time)
  Pre-op: CABG 예정 여부 매칭
  Post-op: K+ 결과값 기반 이상 범위 체크
      │
      ▼  PendingItem[]
[Layer 2: Suggestion Agent]  ← claude-haiku-4-5
  Pre-op: "CPB 후 언제, 어떤 검사가 필요한가" → 계획 초안
  Post-op: "K+ 이상 → 추가로 무엇이 필요한가" → 추가 제안
      │
      ▼  제안 문장 + 요청 초안 + 액션 태그
[Layer 3: Routing Agent]  ← 규칙 기반 (K+ 실측값 있으면 LLM 미호출)
  고칼륨(> 5.5) → 흉부외과
  저칼륨(< 3.5) → 순환기내과
      │
      ▼
  Pre-op 화면 / Post-op 화면
```

---

## 화면 구조

| 화면 | 설명 | 상태 |
|------|------|------|
| **Pre-op** | CABG 예정 — K+ 모니터링 계획 목록 | 구현됨 |
| **Post-op** | CPB 후 — K+ 결과값 기반 추가 제안 목록 | 구현됨 |
| **확인 필요 목록 (F2)** | Reactive 구조 화면 | 보류 |
| **놓친 검사 비율 (F5)** | 팩별·병동별 미측정 비율 | 보류 |

---

## TBD

| 항목 | 내용 | 우선순위 |
|------|------|---------|
| K+ 경계값 확정 | 5.5/3.5 mmol/L를 흉부외과팀과 별도 확정할지 | P1 |
| Layer 2 액션 태그 | Pre-op / Post-op 맥락별 태그 종류 (AIDLC 세션) | P1 |
| Off-pump CABG | CPB 미사용 케이스 별도 팩 여부 | P2 |
| INSPIRE R4 집계 | cpb_off_time 기반 K+ 24h 미측정 비율 집계 | P2 |
| Mg²⁺ 모니터링 확장 | CABG 후 Mg²⁺ 감시 추가 여부 | 보류 |

---

## 향후 로드맵

- **예측 도입**: 수개월 데이터 변화 트렌드 기반 "컨디션 상 추가 검사 필요" 여부 예측. ML 모델 또는 통계 기반. 오늘 스코프 밖.
- **R1·R2 Pre-op/Post-op 확장**: CABG R4 증명 후 순차 적용.

---

## EMR에 개입하지 않는 범위

- **읽기만 한다**: EMR에 기록하거나 오더를 내지 않는다.
- **업무를 끊지 않는다**: 팝업·소리 알림 없이, 회진·인계 때 여는 목록에 모아 보여 준다.
- **근거를 함께 보여 준다**: 제안마다 촉발 조건, 적용 규칙, 판단에 쓴 값을 보여 준다.
- **진단하거나 예측하지 않는다**: 검사를 했는지, 추가 검사가 필요한지만 판단한다.
- **대회에서는 로컬로만 돌린다**: 비식별 데이터와 합성 데이터만 사용한다.

---

## 규칙 팩 구조

### 구현된 팩

| 팩 | 촉발 사건과 조건 | 기대 검사와 감시 창 | 구현 파일 |
|----|----------------|------------------|---------|
| **R1 수술 후 심근손상** | 65세 이상 비-ICU 수술 뒤 퇴실. ASA 3+ 또는 응급 수술 우선 | 트로포닌, 48h | `packs/r1_troponin.py` |
| **R2 신독성 약물 수술 후** | 케토롤락·이부프로펜·반코마이신·푸로세미드 첫 투여. 65세+ 또는 ASA 3+ | 크레아티닌, 48h | `packs/r2_creatinine.py` |
| **R3 칼륨 영향 약물 후 칼륨** | 푸로세미드·에날라프릴·리시노프릴·스피로노락톤 첫 투여. 65세+ 또는 ASA 3+ | 칼륨, 72h | `packs/r3_potassium.py` |
| **R4 관상동맥우회술 후 칼륨** | CPB 종료(`cpb_off_time` not null) | 칼륨, 24h | `packs/r4_cabg.py` |

---

## INSPIRE로 본 놓친 검사 비율

| 팩 | 대상 | 측정 | 놓친 검사 비율 | 설명되는 경우를 뺀 비율 |
|----|------|------|--------------|------------------------|
| R1 트로포닌 | 9,612건 | 6.0% | 94.0% | **57.3%** |
| R2 크레아티닌 | 12,242건 | 30.5% | 69.5% | **39.5%** |
| R3 칼륨 | 집계 필요 | — | — | — |
| R4 CABG 칼륨 | 집계 필요 | — | — | — |

---

## 참고 문헌

- Lim L, Lee H, Jung CW, et al. INSPIRE, a publicly available research dataset for perioperative medicine. *Sci Data*. 2024;11(1):655.
- O'Brien SM, et al. Tight versus standard potassium replacement after cardiac surgery (TIGHT K): a randomized controlled trial. *[NEJM/JAMA]*. 2024. — 1,690명, 보충 기준 4.5 vs 3.6에서 AF 발생률 차이 없음(26.2% vs 27.8%)
- Blecker S, et al. Interrupting providers with clinical decision support to improve care for heart failure. *Int J Med Inform*. 2019;131:103956.
- Ancker JS, et al. Effects of workload, work complexity, and repeated alerts on alert fatigue in a clinical decision support system. *BMC Med Inform Decis Mak*. 2017;17(1):36.
- Kwan JL, et al. Computerised clinical decision support systems and absolute improvements in care. *BMJ*. 2020;370:m3216.
- Li T, et al. Automated electronic alert for the care and outcomes of adults with acute kidney injury. *JAMA Netw Open*. 2024;7(1):e2351710.
- Ivers N, et al. Audit and feedback: effects on professional practice and healthcare outcomes. *Cochrane Database Syst Rev*. 2012;(6):CD000259.
- Uijtendaal EV, et al. Frequency of laboratory measurement and hyperkalaemia in hospitalised patients. *Eur J Clin Pharmacol*. 2011;67(9):933-940.
- Callen J, et al. The safety implications of missed test results for hospitalised patients. *BMJ Qual Saf*. 2011;20(2):194-199.
- Dalal AK, et al. Impact of an automated email notification system for results of tests pending at discharge. *J Am Med Inform Assoc*. 2014;21(3):473-480.
- 식약처 「인공지능 의료기기의 허가·심사 가이드라인」(2022-05-12, 2025-05-07 개정)
