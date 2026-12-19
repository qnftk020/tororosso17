# 놓친 검사를 제안하는 플러그인 '아차'(가칭) PRD

> 이화 메디컬 랄프톤 · Track 2 · Tororosso17  
> 작성일 2026-12-16 · 신영환 · 문헌 확인 반영 방향 정리  
> V2 업데이트 2026-12-19 · 3-Layer AI 에이전트 아키텍처 반영

---

## 한 줄 정의

아차(가칭)는 EMR 옆에서 데이터를 읽기만 하는 플러그인이다. 해야 할 검사가 정해진 시간 안에 빠진 환자를 찾아 '확인 필요'로 제안하고, 팩별 놓친 검사 비율을 보여 준다. 오더와 판단은 의료진이 EMR에서 직접 한다. 트로포닌과 크레아티닌은 데이터로 확인한 첫 두 팩이다.

---

## 방향을 넓히는 이유

트로포닌(R1)과 크레아티닌(R2)을 분석하면서 공백이 같은 모양으로 생긴다는 것을 확인했다. 수술실 퇴실이나 약 투여 같은 사건이 생기면 정해진 시간 안에 따라와야 할 검사가 있지만, 그 검사를 챙기는 사람이나 장치가 따로 없어 빠진다. 같은 모양은 문헌에서도 확인된다. 칼륨 상승 약물을 쓰는 입원 환자의 33~44%는 입원 중 칼륨을 한 번도 재지 않았고(Uijtendaal 2011), 퇴원 때 결과가 나오지 않은 검사는 알림이 없으면 주치의의 38%만 결과를 알았다(Dalal 2014). 그래서 검사마다 앱을 만들지 않고, 사건과 검사의 짝을 규칙 묶음(팩)으로 정의해 바꿔 끼우는 플러그인 하나로 정리한다.

여기서 플러그인은 두 가지를 뜻한다. EMR을 바꾸지 않고 옆에 붙여 쓰는 작은 도구라는 뜻과, 검사 규칙을 팩으로 꽂아 넓혀 가는 구조라는 뜻이다.

---

## 세 가지 기능

| 기능 | 플러그인이 하는 일 | 의료진이 하는 일 |
|------|-------------------|-----------------|
| **확인 필요 목록 (F2)** | 감시 창 안에 기대 검사가 없는 환자를 근거(촉발 사건, 지난 시간, 적용 규칙)와 함께 한 줄로 올린다 | 확인, 요청 초안, 보류 중 하나를 고르고 보류에는 사유를 남긴다 |
| **놓친 검사 비율 (F5)** | 팩별·병동별로 대상 중 창 안에 검사하지 않은 비율과 제안 뒤 처리된 비율을 보여 준다. 사람별로는 나누지 않는다 | 병동 회의나 질 관리에서 추세를 본다 |
| **놓친 검사 제안 (F4)** | 어떤 검사를 언제 더하면 되는지 한 문장으로 제안하고 요청 초안을 만든다(예: 다음 채혈에 트로포닌 추가). 협진이 필요한 경우 라우팅 과를 함께 표시한다 | 초안을 보고 EMR에서 직접 오더하거나 담당자에게 요청한다 |

목록에는 '누락' 대신 '확인 필요'라는 표시를 쓴다. 검사가 없다는 사실만 알리고, 임상적으로 필요 없어 생략한 경우인지는 근거를 본 의료진이 가린다. 기존 PRD의 화면과 처리 흐름은 그대로 쓰며, 가장 크게 바뀌는 부분은 F1 감시 대상 규칙을 팩으로 일반화하는 것이다.

---

## 3-Layer AI 에이전트 아키텍처

플러그인 내부는 세 레이어로 처리 흐름이 나뉜다.

```
환자 DataFrame
      │
      ▼
[Layer 1: Screening]  ← 규칙 기반, 결정론적, LLM 없음
  PackEvaluator · RateAggregator · DataLoader
      │
      ▼  PendingItem[]
[Layer 2: Suggestion Agent]  ← claude-opus-5-5
  "뭐가 빠졌고, 다음 액션은?"
      │
      ▼  제안 문장 + 요청 초안 + 액션 태그
[Layer 3: Routing Agent]  ← claude-opus-5-5
  "협진 필요? → 어느 과?"
      │
      ▼
  F2 확인 필요 목록 / F4 제안 화면 / F5 비율 화면
```

### Layer 1 — Screening (스크리닝)

**역할**: 팩 규칙을 적용해 "이 환자, 지금 검사가 빠졌는가"를 순수 로직으로 판단한다. AI 없음.

**구성 모듈**

| 모듈 | 역할 | 상태 |
|------|------|------|
| `PackEvaluator` | 팩별 필터 조건 + 감시 창 체크 → `List[PendingItem]` | R1·R2 구현 완료 |
| `RateAggregator` | 팩별·병동별 미측정 비율 집계 | 팩 단위 완료, 병동별 breakdown 미구현 |
| `DataLoader` | CSV → 표준 DataFrame 변환 (INSPIRE / 이화 외과) | 미구현 |

**출력**: `PendingItem` — 환자 ID, 팩 ID, 촉발 사건, 경과 시간, 감시 창, 적용 규칙

### Layer 2 — Suggestion Agent (제안 에이전트)

**역할**: Layer 1 결과를 받아 의료진이 읽을 수 있는 제안 문장과 요청 초안을 생성한다.

**모델**: `claude-opus-5-5`

**입력**: `PendingItem` (촉발 사건, 기대 검사, 경과 시간, 적용 규칙)

**출력**
- `suggestion_text`: 한 문장 제안 (예: "다음 채혈에 트로포닌 추가")
- `request_draft`: EMR 붙여넣기용 요청 초안
- `action_tag`: 액션 분류 태그 — **AIDLC 세션으로 확정 예정 (TBD)**

**제약**: 진단·예후 예측 금지. 프롬프트에 "검사 여부만 판단, 임상 해석 금지" 명시.

**상태**: 뼈대 구현 완료 (`agents/suggestion.py`). 액션 태그 확정 후 완성 예정.

### Layer 3 — Routing Agent (협진 라우팅 에이전트)

**역할**: Layer 2 결과 중 다른 과 협진이 필요한 경우를 감지하고, 라우팅 대상 과를 결정한다.

**모델**: `claude-opus-5-5`

**입력**: `PendingItem` + Layer 2 출력 + 환자 컨텍스트 (팩 ID, 약물, 수술 종류)

**출력**
- `needs_consult`: 협진 필요 여부 (`bool`)
- `consult_dept`: 라우팅 대상 과 (예: `"심장내과"`)
- `routing_reason`: 근거 한 줄

**과별 라우팅 조건**: **AIDLC 세션으로 팀과 확정 예정 (TBD)**

| 팩 | 후보 라우팅 과 | 조건 |
|----|-------------|------|
| R1 (트로포닌) | 심장내과 | TBD |
| R2 (크레아티닌) | 신장내과 | TBD |
| 헤파린 뒤 혈소판 (후보) | 혈액종양내과 | TBD |

**상태**: 뼈대 구현 완료 (`agents/routing.py`). 라우팅 조건 확정 후 `ROUTING_RULES` 채울 예정.

---

## INSPIRE로 본 놓친 검사 비율

INSPIRE 공개 데이터의 외과 수술 34,725건에 R1과 R2를 적용한 값이다. 설명되는 경우로 R1은 48시간 안 퇴원이나 사망, 저위험 수술, 전신마취가 아닌 수술을, R2는 48시간 안 퇴원이나 사망과 투석을 뺐고, 두 팩 모두 기록 변칙값을 뺐다.

| 팩 | 대상 | 48시간 안 측정 | 놓친 검사 비율 | 설명되는 경우를 뺀 비율 |
|----|------|--------------|--------------|------------------------|
| R1 트로포닌 | 9,612건 | 6.0% | 94.0% | **57.3%** |
| R2 크레아티닌 | 12,242건 | 30.5% | 69.5% | **39.5%** |

R1 대상의 74.4%는 퇴실 뒤 48시간 안에 채혈을 했지만 트로포닌을 잰 경우는 6.0%였다. 그래서 많은 경우 제안은 '다음 채혈에 트로포닌 추가'처럼 작은 요청이 된다. 목록도 작게 유지할 수 있다. 외과 수술 100건당 목록 항목은 조건 없이 쓰면 45.0건이지만, 조건과 설명되는 경우 제외를 함께 쓰면 5.6건이다.

---

## EMR에 개입하지 않는 범위

- **읽기만 한다**: EMR이나 데이터 추출본을 읽고, EMR에 기록하거나 오더를 내지 않는다. 실제 병원에 붙일 때도 쓰기 권한 없이 읽기 권한만 요청하면 된다.
- **업무를 끊지 않는다**: 팝업이나 소리 알림 없이, 회진이나 인계 때 여는 목록에 모아 보여 준다.
- **근거를 함께 보여 준다**: 제안마다 촉발 사건, 지난 시간, 적용 규칙과 판단에 쓴 값을 보여 주어 의료진이 직접 따져 볼 수 있게 한다.
- **진단하거나 예측하지 않는다**: 공개된 규칙으로 정해진 검사를 했는지만 보고 위험 점수를 만들지 않는다. Layer 2·3 에이전트도 같은 제약을 프롬프트 수준에서 강제한다. 식약처 지침이 비의료기기 예로 드는 '의료인이 환자 정보를 정리·추적하는 도구'에 맞춘 설계이며, 해당 여부는 팀의 해석이므로 출시 전 식약처 검토가 필요하다.
- **대회에서는 로컬로만 돌린다**: 실제 환자 데이터는 쓰지 않고, 대회 제공 비식별 데이터와 합성 데이터만 쓴다.

### 제안 수준을 택한 근거

본문 전문을 확인한 근거 문헌 50편 가운데 설계 선택과 바로 이어지는 결과를 골랐다.

| 설계 선택 | 근거 | 출처 |
|----------|------|------|
| 팝업 없이 사용자가 여는 목록 | 심부전 환자에게 같은 약물 권고를 팝업으로 띄우면 퇴원 시 사용률이 79.6%로 비중단형 74.2%보다 조금 높았지만, 경고가 입원당 평균 25.9건 떴고 98.3%가 닫혔다 | Blecker 2019 |
| 목록을 작게 유지 | 진료당 리마인더가 1건 늘면 수용 가능성이 30% 줄었고, 반복 리마인더 비율이 5%포인트 늘면 10% 줄었다 | Ancker 2017 |
| 보류 사유 기록과 요청 초안 | 비준수 사유를 기록하게 한 시스템은 4.8%포인트, 시스템 안에서 바로 실행하게 한 시스템은 4.4%포인트 효과가 더 컸다 | Kwan 2020 |
| 성공 기준은 놓친 검사 비율 | AKI 경고는 2일 안 크레아티닌 재측정을 92.5%로 일반 진료 75.0%보다 늘렸지만 1차 환자 결과는 바꾸지 못했다 | Li 2024 |
| 비율을 병동에 되돌려 주기 | 감사와 피드백은 권고 진료 준수를 중앙값 4.3%포인트 높였고, 기저 이행이 낮을수록 효과가 컸다 | Ivers 2012 |
| 목록의 담당자 지정 | 외래 약물 검사 감시 시험 가운데 유의한 개선을 보인 무작위 시험 3편은 모두 약사가 개입하는 방식을 포함했다 | Fischer 2010 |
| 공백이 큰 팩만 켜기 | 입원 환자 칼륨 감시 리마인더는 72시간을 넘는 감시 간격을 줄이지 못했다(4.66% 대 4.06%). 이 병원은 이미 평균 24시간 미만 간격으로 칼륨을 재고 있었다 | Beeler 2019 |

이 선택으로 잃는 것도 있다. 같은 연구에서 비중단형 권고는 팝업보다 퇴원 시 사용률이 5.4%포인트 낮았고(Blecker 2019), EMR 안에서 바로 실행하지 않으므로 그만큼의 효과도 기대하기 어렵다(Kwan 2020). 외래에서 비중단형 검사 권고를 띄운 무작위 시험은 검사 시행을 늘리지 못했고(39% 대 41%, Lo 2009), 입원 환자의 비중단형 칼륨 리마인더도 효과가 없었다(Beeler 2019). 그래서 요청 초안으로 의료진이 할 일을 줄이고, 놓친 검사 비율을 추적해 잃는 효과를 숫자로 확인한다.

---

## 선행 연구와 차별점

약물과 검사의 짝을 규칙으로 감시하는 리마인더는 외래에서 이미 시험되었고, 화면에 보여 주기만 한 경우는 효과가 없었다(Matheny 2008; Lo 2009). 퇴원 뒤 결과 알림은 주치의의 인지를 높였지만(76% 대 38%, Dalal 2014) 조치 기록은 늘리지 못했다(60.7% 대 56.3%, Dalal 2018). 따라서 규칙 자체를 차별점으로 내세울 수 없다. 이번 검색에서 입원 병동이나 수술 후 환자의 놓친 검사를 담당자용 목록으로 보여 주고 효과를 평가한 연구는 찾지 못했으나, 체계적 검색은 아니다.

---

## 규칙 팩 구조

모든 팩은 촉발 사건, 기대 검사, 감시 창, 제외 조건, 우선 조건 다섯 항목으로 정의한다. 팩을 바꿔 끼워도 목록, 처리 기록, 비율 화면은 그대로 쓰고, 팩마다 근거 문헌이나 데이터 확인 상태를 함께 적는다.

### 데이터로 확인한 팩

| 데이터로 확인한 팩 | 촉발 사건과 우선 조건 | 기대 검사와 감시 창 |
|-----------------|-------------------|------------------|
| **R1 수술 후 심근손상** | 65세 이상 외과 수술 뒤 수술실 퇴실(ICU 미입실). 우선 조건은 ASA 3 이상 또는 응급 수술 | 트로포닌, 퇴실 뒤 48시간 |
| **R2 신독성 약물 수술 후** | 케토롤락, 이부프로펜, 반코마이신, 푸로세미드 첫 투여. 우선 조건은 65세 이상 또는 ASA 3 이상 | 크레아티닌, 투여 뒤 48시간 |

### 후보 팩

| 후보 팩 | 촉발 사건 | 기대 검사와 감시 창 | 문헌 확인과 남은 일 |
|--------|----------|------------------|------------------|
| **약물 뒤 칼륨** | 칼륨에 영향을 주는 약물 시작(푸로세미드, RAS 억제제, 칼륨 보존 이뇨제, 칼륨 보충제) | 칼륨. 창은 정의 필요(문헌은 입원 중 1회 이상, 48~72시간 간격을 씀) | 입원 근거 확인(Uijtendaal 2011; Eliacik 2015). 리마인더 효과가 없던 시험 있음(Beeler 2019). INSPIRE 집계 필요 |
| **헤파린 뒤 혈소판** | 수술 후 미분획 헤파린 또는 큰 수술 뒤 저분자 헤파린 시작 | 혈소판. 4일째부터 14일째까지 2~3일 간격 | 지침 확인(Cuker 2018, 조건부 권고). 공백 크기 문헌은 전문 미확보. INSPIRE 집계 필요 |
| **이상 결과 재검** | 칼륨 이상 결과 | 칼륨 재검. 창을 정한 근거 문헌 없음 | 결과 추적 누락은 확인(Callen 2011; Challen 2020). 재검 공백의 직접 근거 없음. 결과값을 읽는 범위 결정 필요 |
| **퇴원 뒤 결과** | 퇴원 때 결과가 나오지 않은 검사 | 결과 확인과 조치. 결과 확정 뒤 | 무작위 시험 2건 확인(Dalal 2014; Dalal 2018). 결과 확정 시각 자료 필요 |

---

## 데모와 팀에서 정할 것

- **데모**: R1과 R2를 켠 확인 필요 목록, 제안 문장(Layer 2), 협진 라우팅(Layer 3), 놓친 검사 비율 화면을 보여 주고, 설정에서 팩 하나를 더 켜면 같은 목록에 다른 환자가 오르는 장면을 합성 데이터로 보여 준다.
- **당일 데이터**: 이화 외과 데이터는 나이가 5세 구간이고 크레아티닌 1일·7일 값이 있다. 트로포닌 변수는 당일 확인해야 하고, 약물 정보가 수술 전 처방 여부여서 R2는 그대로 쓰기 어렵다. 실제 데이터로 보일 팩은 당일 정한다.
- **정할 것 (TBD)**
  - Layer 2 액션 태그 종류 (AIDLC 세션)
  - Layer 3 과별 라우팅 조건 (AIDLC 세션)
  - 데모에서 켤 세 번째 팩
  - 이상 결과 재검 팩을 범위에 넣을지 여부

### 데모 원칙

- **기저 공백이 큰 상황에서 출발한다**: 촉발 사건으로 수술실 퇴실을 쓴다. R1의 48시간 측정률은 6.0%였다. 효과가 없던 시험 가운데 두 건은 기저 이행이 이미 90%를 넘는 환경이었다(Matheny 2008; Beeler 2019).
- **비율을 먼저 잰다**: 팩을 켜기 전에 놓친 검사 비율을 재고, 그 값을 팩을 고르는 기준이자 병동에 되돌려 주는 지표로 쓴다.
- **담당자와 실행 수단을 둔다**: 목록의 담당자(입원 전담 간호사, 병동 전공의)를 정하고 요청 초안과 보류 사유로 처리를 닫는다.

---

## 해석 범위

INSPIRE 수치는 한 기관 환자의 50% 표본에 팀이 정한 규칙을 적용한 관찰 집계다. 놓친 검사 비율에는 임상적으로 필요 없어 생략한 경우가 섞여 있으므로 잘못된 진료의 비율로 읽지 않는다. 제안 수준 설계의 근거는 심부전 약물, AKI, 1차 진료처럼 다른 상황의 경고와 권고에서 나온 결과다. 후보 팩은 문헌으로 배경만 확인했고 INSPIRE 집계는 하지 않았다. 헤파린 팩의 공백 크기는 전문을 확보한 문헌이 없다. 담당자가 여는 놓친 검사 목록이 입원 병동에서 검사 시행을 늘린다는 근거는 아직 없으며, 가장 가까운 형태의 입원 시험은 효과를 보이지 못했다(Beeler 2019).

---

## 참고 문헌

- Lim L, Lee H, Jung CW, et al. INSPIRE, a publicly available research dataset for perioperative medicine. *Sci Data*. 2024;11(1):655. doi:10.1038/s41597-024-03517-4. 이 문서의 INSPIRE 수치는 팀 컴퓨터에서 INSPIRE v1.4.2에 집계 스크립트(inspire_funnel.py, 2026-12-12)를 돌린 결과다.
- Blecker S, et al. Interrupting providers with clinical decision support to improve care for heart failure. *Int J Med Inform*. 2019;131:103956.
- Ancker JS, et al. Effects of workload, work complexity, and repeated alerts on alert fatigue in a clinical decision support system. *BMC Med Inform Decis Mak*. 2017;17(1):36.
- Kwan JL, et al. Computerised clinical decision support systems and absolute improvements in care: meta-analysis of controlled clinical trials. *BMJ*. 2020;370:m3216.
- Li T, et al. Automated electronic alert for the care and outcomes of adults with acute kidney injury. *JAMA Netw Open*. 2024;7(1):e2351710.
- Ivers N, et al. Audit and feedback: effects on professional practice and healthcare outcomes. *Cochrane Database Syst Rev*. 2012;(6):CD000259.
- Uijtendaal EV, et al. Frequency of laboratory measurement and hyperkalaemia in hospitalised patients using serum potassium concentration increasing drugs. *Eur J Clin Pharmacol*. 2011;67(9):933-940.
- Eliacik E, et al. Potassium abnormalities in current clinical practice: frequency, causes, severity and management. *Med Princ Pract*. 2015;24(3):271-275.
- Beeler PE, et al. Negligible impact of highly patient-specific decision support for potassium-increasing drug-drug interactions. *Swiss Med Wkly*. 2019;149:w20035.
- Cuker A, et al. American Society of Hematology 2018 guidelines for management of venous thromboembolism: heparin-induced thrombocytopenia. *Blood Adv*. 2018;2(22):3360-3392.
- Callen J, et al. The safety implications of missed test results for hospitalised patients: a systematic review. *BMJ Qual Saf*. 2011;20(2):194-199.
- Challen R, et al. Factors influencing digital review of pathology test results in an inpatient setting. *JAMIA Open*. 2020;3(2):290-298.
- Dalal AK, et al. Impact of an automated email notification system for results of tests pending at discharge. *J Am Med Inform Assoc*. 2014;21(3):473-480.
- Dalal AK, et al. The impact of automated notification on follow-up of actionable tests pending at discharge. *J Gen Intern Med*. 2018;33(7):1043-1051.
- Matheny ME, et al. A randomized trial of electronic clinical reminders to improve medication laboratory monitoring. *J Am Med Inform Assoc*. 2008;15(4):424-429.
- Lo HG, et al. Impact of non-interruptive medication laboratory monitoring alerts in ambulatory care. *J Am Med Inform Assoc*. 2009;16(1):66-71.
- Fischer SH, et al. Impact of health information technology interventions to improve medication laboratory monitoring for ambulatory patients. *J Am Med Inform Assoc*. 2010;17(6):631-636.
- 식약처 「인공지능 의료기기의 허가·심사 가이드라인」(2022-05-12, 2025-05-07 개정)
