# test_main_agent API 실행 가이드

`-api test_main_agent` 옵션으로 스크립트를 구동할 때의 상세 사용 설명서입니다.

## 1. 개요 및 대상 API 정보
- **대상 서비스**: LangGraph 기반 중앙 라우팅 에이전트 서비스
- **기본 엔드포인트 URL**: `http://127.0.0.1:8080/query`
- **기본 헬스체크 URL**: `http://127.0.0.1:8080/health`
- **기본 질문 파일**: `questions/test_main_agent/agent_example_questions.txt`

## 2. 주요 동작 특징

### 의도 분류 및 카테고리 분기
`test_main_agent`는 자연어 질문을 입력받아 두 가지 카테고리로 분류합니다:
1. **`SQL_GENERATION`**:
   - 데이터 집계, 통계, 테이블 조회 등의 질의로 판정되면 백엔드로 위임하여 SQL을 생성합니다.
   - 스크립트는 이 응답(inner response)을 파싱하여 지정된 생성 방식(llm, metricflow 등)과 일치하는 경우 결과 SQL을 파일로 저장합니다.
2. **`GENERAL`**:
   - 인사말, 시스템 사용법, 일반 잡담으로 판정되면 LLM의 자연어 답변만 리턴합니다.
   - 스크립트 배치 테스트에서는 이 카테고리로 판정된 질문을 무해하게 **자동 건너뛰기(Skip)** 처리하고 로그에 남깁니다.

### Human-in-the-Loop (HITL) 및 자동 승인
- MetricFlow 컴파일이 실패하여 사용자에게 LLM Fallback 시도 여부를 묻는 등 추가 동의가 필요한 상황에서는 API가 대기(`is_waiting_clarification: true`) 상태를 반환합니다.
- 스크립트 실행 시 `--auto-approve` 플래그를 추가하면, 승인 대기 상태 감지 시 자동으로 승인 응답(`approval: true`)을 빌드하여 해당 세션을 즉시 재개합니다.
- `--auto-approve`가 없으면 해당 세션 질문은 건너뜁니다.

## 3. 질문 파일 예시 (`agent_example_questions.txt`)
- SQL 유도 질문, 일반 질의 질문, Fallback 유도 질문이 골고루 섞여 에이전트의 흐름 분기를 복합적으로 테스트하기 좋습니다.

## 4. 추천 실행 커맨드

### 1) 일반 배치 실행 (대화형 대기 발생 시 스킵)
```powershell
.\venv312\Scripts\python.exe run_example_questions.py --api test_main_agent
```

### 2) HITL 대기 시 자동 승인 및 질문 파일 명시적 지정 실행 (추천)
```powershell
.\venv312\Scripts\python.exe run_example_questions.py `
  --api test_main_agent `
  --auto-approve `
  --questions-file questions\test_main_agent\agent_example_questions.txt
```

### 3) 추가 파라미터(예: generation_mode 변경) 지정 실행
```powershell
.\venv312\Scripts\python.exe run_example_questions.py `
  --api test_main_agent `
  --auto-approve `
  --questions-file questions\test_main_agent\agent_example_questions.txt `
  --params '{\"generation_mode\": \"metricflow\"}'
```
