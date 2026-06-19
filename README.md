# run_example_questions 사용 가이드

이 프로젝트는 자연어 질문 파일에서 질문 목록을 순차적으로 읽어, 지정된 FastAPI 백엔드 API 서비스 엔드포인트를 호출하고 최종 생성된 물리 SQL 파일들을 수집 및 저장하는 통합 배치 검증 스크립트입니다.

---

## 1. 프로젝트 디렉터리 구조
- `run_example_questions.py`: 스크립트 핵심 진입점.
- `config/run_example_questions.yml`: 호출할 대상 API들의 레지스트리 정보(URL, 헬스체크 주소, 요청 형식 등) 및 로깅 환경 정의.
- `questions/`: 대상 API 환경에 따라 분류된 질문 셋과 하위 상세 가이드가 위치함.
  - [dbt-llm-metricflow-sqlglot-fastapi/](file:///c:/Users/superuser/Downloads/code/run_example_questions/questions/dbt-llm-metricflow-sqlglot-fastapi/README.md): SQL 컴파일러 백엔드 직접 호출용 질문 및 가이드.
  - [test_main_agent/](file:///c:/Users/superuser/Downloads/code/run_example_questions/questions/test_main_agent/README.md): LangGraph/HITL 라우팅 에이전트 호출용 질문 및 가이드.

---

## 2. CLI 실행 매개변수 안내

| 옵션명 | 타입 | 기본값 | 설명 |
|---|---|---|---|
| `-api` 또는 `--api` | `str` | `dbt-llm-metricflow-sqlglot-fastapi` | 호출할 대상 API 레지스트리 키입니다. |
| `--api-list` | 플래그 | - | 설정된 모든 API의 접속 정보 및 헬스 체크 실시간 온라인 상태를 출력하고 즉시 종료합니다. |
| `--auto-approve` | 플래그 | - | 에이전트 서비스가 추가 승인(HITL)을 대기하는 상태일 경우, 자동으로 승인 메시지를 전송하여 세션을 이어서 계속 진행합니다. |
| `--params` | `str` | - | API 요청 페이로드에 병합할 추가 인자들을 JSON 문자열 형식으로 지정합니다 (예: `'{"generation_mode": "llm"}'`). |
| `--questions-file` | `str` | - | 질문 텍스트 파일 경로입니다. 기본적으로 선택한 API에 할당된 기본 파일이 적용됩니다. |

---

## 3. 대표 실행 커맨드

### 1) 사용 가능한 API 및 통신 상태 확인
```powershell
.\venv312\Scripts\python.exe run_example_questions.py --api-list
```

### 2) 특정 API 및 추가 파라미터를 지정하여 기본 질문 셋 실행
```powershell
.\venv312\Scripts\python.exe run_example_questions.py --api dbt-llm-metricflow-sqlglot-fastapi --params '{\"generation_mode\": \"llm\"}'
```

---

## 4. 대상 API별 상세 매뉴얼
개별 API의 특징, 의도 카테고리 매핑, HITL 시나리오 등 구체적인 설명은 각 폴더의 가이드 문서를 확인해 주세요.
- **SQL 컴파일러 백엔드 직접 조회**: [questions/dbt-llm-metricflow-sqlglot-fastapi/README.md](file:///c:/Users/superuser/Downloads/code/run_example_questions/questions/dbt-llm-metricflow-sqlglot-fastapi/README.md)
- **LangGraph 라우팅 에이전트 조회**: [questions/test_main_agent/README.md](file:///c:/Users/superuser/Downloads/code/run_example_questions/questions/test_main_agent/README.md)
