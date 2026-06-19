# dbt-llm-metricflow-sqlglot-fastapi API 실행 가이드

`-api dbt-llm-metricflow-sqlglot-fastapi` 옵션으로 스크립트를 구동할 때의 상세 사용 설명서입니다.

## 1. 개요 및 대상 API 정보
- **대상 서비스**: FastAPI 백엔드 SQL 컴파일러/생성기 서비스
- **기본 엔드포인트 URL**: `http://127.0.0.1:8000/generate-sql`
- **기본 헬스체크 URL**: `http://127.0.0.1:8000/health`
- **기본 질문 파일**: `questions/dbt-llm-metricflow-sqlglot-fastapi/llm_example_questions.txt`

## 2. 주요 동작 특징

### 생성 모드별 동작 및 질문 대응
이 API는 `--params` 파라미터의 `"generation_mode"` 키로 전달된 파이프라인 방식을 수행하여 물리 SQL을 작성합니다. 각 모드에 맞춰 질문 파일 및 옵션을 조합해 사용해야 높은 테스트 통과율을 보장할 수 있습니다.

1. **`llm` 모드**:
   - 자연어 질문을 LLM 프롬프트에 주입하여 SQL 구문을 즉시 해석/작성하도록 지시합니다.
   - **추천 질문 파일**: `questions/dbt-llm-metricflow-sqlglot-fastapi/llm_example_questions.txt` (일반적인 테이블 조인 및 집계 연산 요구 사항 위주)
2. **`metricflow` 모드**:
   - 질문으로부터 MetricFlow 의미 구조(Semantic Layer)상의 메트릭 이름과 차원 명세를 정밀 추출하여 시맨틱 SQL을 컴파일합니다.
   - **추천 질문 파일**: `questions/dbt-llm-metricflow-sqlglot-fastapi/metricflow_example_questions.txt` (시맨틱 메트릭 및 차원 구조가 명시된 문장)
3. **`fallback` 모드**:
   - 시맨틱 컴파일 오류 시 LLM 기반의 SQL 생성으로 자동 대체 처리하는 흐름을 검증합니다.
4. **`any` 모드 / 미기입 (`auto`)**:
   - 백엔드의 자동 흐름 제어(Auto Flow)를 통과하여 최적의 통계로 성공한 임의의 방식 결과를 모두 기록합니다.

### `--params`를 통해 제어 가능한 전용 파라미터
메인 스크립트에서는 제거되었으나, `--params` 옵션의 JSON 키-값을 통해 아래의 백엔드 제어 변수들을 자유롭게 재정의하여 전달할 수 있습니다:

| 파라미터명 | 타입 | 기본값 (config 기준) | 설명 |
|---|---|---|---|
| `"generation_mode"` | `str` | `"auto"` | SQL 생성 모드를 강제 지정합니다 (`"llm"`, `"metricflow"`, `"fallback"`, `"auto"`). |
| `"dbt_project"` | `str` | `"jaffle-shop"` | 컴파일 대상이 될 dbt 프로젝트 이름입니다. |
| `"dialect"` | `str` | `"duckdb"` | sqlglot 컴파일러가 최종 쿼리를 렌더링할 SQL 문법 규격입니다. |
| `"debug"` | `bool` | `false` | `true` 설정 시 최적화 적용 이전의 MetricFlow raw SQL 및 명령어 파일(.mf)을 `generated_sql/metricflow_tmp/` 경로에 보존합니다. |

---

## 3. 추천 실행 커맨드

`--params` 옵션에 JSON을 전달할 때, **Windows PowerShell** 환경에서는 내부의 큰따옴표(`"`)를 백슬래시(`\`)로 이스케이프해주어야 올바르게 파싱됩니다.
* 예: `'{\"generation_mode\": \"metricflow\", \"dbt_project\": \"sql_to_semantic_pkg_테스트용\", \"debug\": true}'`

실행하는 작업 디렉터리에 따라 경로 지정 방식 및 결과물 저장 위치가 달라집니다. 아래의 예시를 참고하세요.

### 1) `run_example_questions` 프로젝트 디렉터리 기준 실행
스크립트(`run_example_questions.py`)가 위치한 루트 폴더에서 직접 구동할 때의 명령입니다.
```powershell
.\venv312\Scripts\python.exe run_example_questions.py `
  --api dbt-llm-metricflow-sqlglot-fastapi `
  --questions-file questions\dbt-llm-metricflow-sqlglot-fastapi\metricflow_example_questions.txt `
  --params '{\"generation_mode\": \"metricflow\", \"dbt_project\": \"sql_to_semantic_pkg_테스트용\", \"debug\": true}'
```

### 2) `dbt-llm-metricflow-sqlglot-fastapi` API 디렉터리 기준 실행
API 백엔드 서버 소스코드가 위치한 형제 폴더에서 상대 경로로 스크립트를 호출할 때의 명령입니다.
```powershell
python ../run_example_questions/run_example_questions.py `
  --api dbt-llm-metricflow-sqlglot-fastapi `
  --questions-file ..\run_example_questions\questions\dbt-llm-metricflow-sqlglot-fastapi\metricflow_example_questions.txt `
  --params '{\"generation_mode\": \"metricflow\", \"dbt_project\": \"sql_to_semantic_pkg_테스트용\", \"debug\": true}'
```

---

## 4. 실행 성공 시 생성되는 파일 정보

API 서버와 클라이언트 스크립트가 실행되는 작업 디렉터리에 따라 저장 경로가 각각 다르게 결정됩니다:

1. **최종 최적화 SQL (`*.sql`)**:
   - API 서버가 구동 중인 디렉터리 기준으로 생성됩니다.
   - API 서버가 `dbt-llm-metricflow-sqlglot-fastapi` 폴더에서 구동 중이므로, 해당 폴더의 `generated_sql\metricflow\*.sql` 경로에 저장됩니다. (sqlglot 최적화 및 컬럼 한글화 적용 완료)
2. **컴파일 단계 raw SQL (`*.sql`)** *(디버그 모드 `"debug": true` 시에만 생성)*:
   - 클라이언트 스크립트(`run_example_questions.py`)가 실행되는 디렉터리 기준으로 생성됩니다.
   - 스크립트 실행 디렉터리의 `generated_sql\metricflow_tmp\*.sql` 경로에 저장됩니다. (디버그용 최적화 전 순수 MetricFlow SQL)
3. **CLI 커맨드 질의 (`*.mf`)** *(디버그 모드 `"debug": true` 시에만 생성)*:
   - 클라이언트 스크립트(`run_example_questions.py`)가 실행되는 디렉터리 기준으로 생성됩니다.
   - 스크립트 실행 디렉터리의 `generated_sql\metricflow_tmp\*.mf` 경로에 저장됩니다. (디버그용 CLI 질의 쿼리 명령어)

```
