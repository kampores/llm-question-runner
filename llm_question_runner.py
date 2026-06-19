# 작성일: 2026-06-15
# 설계자: 김유상
# 설계자 소속: 경포씨엔씨
# 설계자 이메일: bakkus@kpcnc.co.kr, bakkus@daum.net

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# parent of ROOT is the 'code' directory containing 'agent_common'
CODE_DIR = ROOT.parent
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))
# If agent_common is in editable mode or we want to support direct import:
AGENT_COMMON_SRC = CODE_DIR / "agent_common" / "src"
if AGENT_COMMON_SRC.exists() and str(AGENT_COMMON_SRC) not in sys.path:
    sys.path.insert(0, str(AGENT_COMMON_SRC))

from agent_common.config_loader import configure, project_path, setting
app_setting = setting
from agent_common.logging_config import ProjectLogger



configure(Path(__file__).resolve().parent / "config")
ProjectLogger.configure(setting, project_path)
logger = ProjectLogger.get_logger("scripts.llm_question_runner")


MODE_GENERATORS = {
    "llm": {"local_llm", "local_llm_retry"},
    "metricflow": {"metricflow_router"},
    "fallback": {"fallback"},
}


class ExampleSqlGenerator:
    """예제 질문을 FastAPI POST로 호출하고 선택한 생성 방식의 SQL만 남긴다."""

    def __init__(self, args: argparse.Namespace) -> None:
        """예제 SQL 생성에 필요한 실행 옵션과 상태값을 준비한다."""
        self.args = args
        self.saved = 0
        self.skipped = 0

        # Load API configurations
        apis = setting("llm_question_runner.apis", {})
        self.api_name = args.api
        if self.api_name not in apis:
            raise ValueError(f"Unknown API: '{self.api_name}'. Available APIs: {list(apis.keys())}")
        
        self.api_config = apis[self.api_name]
        self.api_url = self.api_config.get("url")
        self.request_type = self.api_config.get("request_type", "generate-sql")
        
        # Determine the questions file to use
        if not args.questions_file:
            default_questions_file = self.api_config.get("default_questions")
            if default_questions_file:
                self.questions_file = default_questions_file
            else:
                self.questions_file = str(setting("llm_question_runner.questions_file"))
        else:
            self.questions_file = args.questions_file

        # Resolve defaults from API configuration
        self.dialect = self.api_config.get("dialect", "duckdb")
        self.dbt_project = self.api_config.get("dbt_project", "jaffle-shop")
        self.debug = bool(self.api_config.get("debug", False))

    def run(self) -> None:
        """질문 목록을 순회하며 예제 SQL 생성을 수행한다."""
        questions = load_questions(self.questions_file)
        logger.info("Starting SQL generation using API: '%s' (URL: %s)", self.api_name, self.api_url)
        logger.info("Questions file: %s (%d questions found)", self.questions_file, len(questions))

        for question in questions:
            self._generate_for_question(question)

        logger.info("saved=%s skipped=%s", self.saved, self.skipped)

    def _generate_for_question(self, question: str) -> None:
        """단일 질문을 API에 보내고 선택한 생성 방식의 결과만 남긴다."""
        # Parse params
        extra_params = {}
        if self.args.params:
            try:
                extra_params = json.loads(self.args.params)
            except Exception as exc:
                logger.error("Failed to parse --params JSON: %s", exc)
                self.skipped += 1
                return

        # Resolve request parameters (prioritize extra_params, fall back to API config defaults)
        dbt_project = extra_params.get("dbt_project", self.dbt_project)
        dialect = extra_params.get("dialect", self.dialect)
        debug = bool(extra_params.get("debug", self.debug))

        # Call API and get payload used
        try:
            response, payload = call_api(
                question,
                self.api_url,
                self.request_type,
                dbt_project,
                dialect,
                self.args,
                extra_params,
            )
        except RuntimeError as exc:
            self.skipped += 1
            logger.warning("skip_error question=%s error=%s", question, exc)
            return

        # 만약 라우팅 쿼리 형식이라면 외부 응답을 먼저 파싱하고 에이전트 분류결과를 판단한다.
        if self.request_type == "query":
            category = response.get("category")
            is_waiting = response.get("is_waiting_clarification", False)
            session_id = response.get("session_id")
            
            if is_waiting:
                if self.args.auto_approve:
                    logger.info("HITL state: API is waiting for clarification. Resuming session with auto-approval. session_id=%s", session_id)
                    try:
                        response = call_api_resume(self.api_url, session_id, True, self.args, extra_params)
                        category = response.get("category")
                        is_waiting = response.get("is_waiting_clarification", False)
                        if is_waiting:
                            self.skipped += 1
                            logger.warning("skip_error: API is still waiting for clarification after resumption. session_id=%s", session_id)
                            return
                        if category == "GENERAL":
                            self.skipped += 1
                            logger.info("skip (category=GENERAL after resumption) question=%s response=%s", question, response.get("response"))
                            return
                        inner_response = response.get("response")
                        if not isinstance(inner_response, dict):
                            self.skipped += 1
                            logger.warning("skip_error: Expected dict inner response after resumption but got: %s", inner_response)
                            return
                        response = inner_response
                    except RuntimeError as exc:
                        self.skipped += 1
                        logger.warning("skip_error: Failed to resume session question=%s error=%s", question, exc)
                        return
                else:
                    self.skipped += 1
                    logger.warning("HITL state: API is waiting for clarification. skipping question=%s session_id=%s (use --auto-approve to enable auto-approval)", question, session_id)
                    return
            
            elif category == "GENERAL":
                self.skipped += 1
                logger.info("skip (category=GENERAL) question=%s response=%s", question, response.get("response"))
                return
            else:
                inner_response = response.get("response")
                if not isinstance(inner_response, dict):
                    self.skipped += 1
                    logger.warning("skip_error: Expected dict inner response for SQL_GENERATION but got: %s", inner_response)
                    return
                response = inner_response

        # 이후 단계는 SQL 생성기 응답 분석 (dbt-llm-metricflow-sqlglot-fastapi 포맷)
        generated_by = response.get("generated_by")
        if not generated_by:
            self.skipped += 1
            logger.warning("skip_error: No 'generated_by' field in SQL generation response. Response: %s", response)
            return

        # Determine accepted generators dynamically based on payload generation_mode
        generation_mode = payload.get("generation_mode", "auto")
        accepted_generators = MODE_GENERATORS.get(generation_mode)

        if accepted_generators is not None and generated_by not in accepted_generators:
            self.skipped += 1
            logger.info("skip generated_by=%s question=%s", generated_by, question)
            for warning in response.get("warnings", []):
                logger.warning("api_warning question=%s warning=%s", question, warning)
            return

        file_path = response.get("sql_file_path")
        sql_content = response.get("sql")
        if file_path and sql_content:
            local_file = ROOT / file_path
            local_file.parent.mkdir(parents=True, exist_ok=True)
            local_file.write_text(sql_content.rstrip() + "\n", encoding="utf-8")
            self.saved += 1
            logger.info("save generated_by=%s file_path=%s", generated_by, str(local_file.relative_to(ROOT)))
        else:
            self.skipped += 1
            logger.warning("skip_error: API response does not contain 'sql' or 'sql_file_path'. response=%s", response)
            return

        # 디버그 모드가 활성화되어 있고 MetricFlow 생성 결과인 경우 최적화 전 SQL 및 CLI 쿼리를 metricflow_tmp에 저장
        if debug and generated_by == "metricflow_router":
            tmp_dir_path = app_setting("api.generated_sql_dirs.metricflow_tmp", "generated_sql/metricflow_tmp")
            tmp_dir = ROOT / tmp_dir_path
            tmp_dir.mkdir(parents=True, exist_ok=True)
            
            file_name = Path(file_path).name
            
            # 최적화 전 raw SQL 저장
            if response.get("raw_sql"):
                raw_sql = response["raw_sql"]
                tmp_file = tmp_dir / file_name
                tmp_file.write_text(raw_sql.rstrip() + "\n", encoding="utf-8")
                logger.info("save raw_sql (before optimization) file_path=%s", str(tmp_file.relative_to(ROOT)))

            # MetricFlow CLI 입력 쿼리(mf_query)가 있으면 .mf 확장자 파일로 동일 경로에 저장
            if response.get("metricflow_query"):
                mf_query = response["metricflow_query"]
                mf_file_name = Path(file_name).with_suffix(".mf")
                mf_file = tmp_dir / mf_file_name
                mf_file.write_text(mf_query.rstrip() + "\n", encoding="utf-8")
                logger.info("save metricflow_query file_path=%s", str(mf_file.relative_to(ROOT)))


def print_api_list() -> None:
    """현재 사용 가능한 API 목록과 활성화 여부를 점검하여 보여준다."""
    apis = setting("llm_question_runner.apis", {})
    if not apis:
        print("설정된 API가 없습니다.")
        return

    print("=" * 90)
    print(f"{'API Name':<40} | {'Status':<10} | {'URL'}")
    print("=" * 90)

    for api_name, api_config in apis.items():
        url = api_config.get("url", "")
        health_url = api_config.get("health_url", "")
        
        # Check health status
        status_str = "Unknown"
        if health_url:
            try:
                req = Request(health_url, method="GET")
                with urlopen(req, timeout=1.5) as resp:
                    if resp.status == 200:
                        status_str = "Active"
                    else:
                        status_str = f"HTTP {resp.status}"
            except Exception:
                status_str = "Inactive"
        else:
            status_str = "No Health"

        print(f"{api_name:<40} | {status_str:<10} | {url}")
        desc = api_config.get("description", "")
        if desc:
            print(f"  Description: {desc}")
        print("-" * 90)


def main() -> None:
    """예제 질문을 FastAPI POST로 호출하고 선택한 생성 방식의 SQL만 남긴다."""
    args = parse_args()
    if args.api_list:
        print_api_list()
        sys.exit(0)
    
    try:
        ExampleSqlGenerator(args).run()
    except Exception as exc:
        logger.exception("Execution failed: %s", exc)
        sys.exit(1)


def parse_args() -> argparse.Namespace:
    """예제 질문 실행 및 SQL 생성 스크립트 실행 옵션을 파싱한다."""
    parser = argparse.ArgumentParser(description="Execute example questions and generate SQL files through the FastAPI /generate-sql endpoint.")
    parser.add_argument(
        "-api",
        "--api",
        default=str(setting("llm_question_runner.default_api", "dbt-llm-metricflow-sqlglot-fastapi")),
        help="Target API to send requests to.",
    )
    parser.add_argument(
        "--api-list",
        action="store_true",
        help="Show available APIs configured in the system and exit.",
    )
    parser.add_argument(
        "--questions-file",
        default="",
        help="Text file containing one natural-language question per line. Defaults to the API's configured default file.",
    )
    parser.add_argument(
        "--auto-approve",
        action="store_true",
        help="에이전트가 HITL(Human-in-the-Loop) 승인 대기 상태일 때 자동으로 승인을 보내 프로세스를 재개합니다.",
    )
    parser.add_argument(
        "--params",
        default="",
        help="JSON string of additional arguments to merge into the request payload (e.g. '{\"generation_mode\": \"llm\"}').",
    )
    return parser.parse_args()


def load_questions(questions_file: str) -> list[str]:
    """설정 파일에 지정된 예제 질문 텍스트 파일을 읽는다."""
    questions_path = project_path(questions_file)
    lines = questions_path.read_text(encoding="utf-8").splitlines()
    return [
        line.strip()
        for line in lines
        if line.strip() and not line.strip().startswith("#")
    ]


def call_api(
    question: str,
    url: str,
    request_type: str,
    dbt_project: str,
    dialect: str,
    args: argparse.Namespace,
    extra_params: dict,
) -> tuple[dict, dict]:
    """FastAPI 엔드포인트를 POST로 호출한다."""
    if request_type == "generate-sql":
        payload = {
            "question": question,
            "dbt_project": dbt_project,
            "dialect": dialect,
            "generation_mode": "auto",
            "write_file": True,
        }
    elif request_type == "query":
        payload = {
            "query": question,
            "generation_mode": "auto",
        }
    else:
        raise ValueError(f"Unknown request_type: '{request_type}'")

    # Merge extra parameters passed in JSON
    payload.update(extra_params)

    request = Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=300) as response:
            return json.loads(response.read().decode("utf-8")), payload
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {body}") from exc
    except URLError as exc:
        raise RuntimeError(f"Could not connect to API: {exc.reason}") from exc


def call_api_resume(url: str, session_id: str, approval: bool, args: argparse.Namespace, extra_params: dict) -> dict:
    """FastAPI 대화형(HITL) 세션 재개 엔드포인트를 POST로 호출한다."""
    payload = {
        "session_id": session_id,
        "approval": approval,
        "generation_mode": "auto",
    }
    payload.update(extra_params)
    
    # We don't want to pass fields like 'query' or 'question' to the resume endpoint
    payload.pop("query", None)
    payload.pop("question", None)

    request = Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=300) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {body}") from exc
    except URLError as exc:
        raise RuntimeError(f"Could not connect to API: {exc.reason}") from exc


if __name__ == "__main__":
    main()
