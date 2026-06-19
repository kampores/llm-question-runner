/* Aggregate Inputs for Simple Metrics */ /* Compute Metrics via Expressions */ /* Order By ['metric_time__month', 'branch_code', 'profitability_id__deposit_category'] Limit 20 */ /* Write to DataTable */
SELECT
  STRFTIME(metric_time__month, '%Y%m%d') AS metric_time__month,
  branch_code,
  profitability_id__deposit_category,
  SUM(__interest_income_expense) AS interest_income_expense,
  SUM(__funding_cost) AS funding_cost,
  SUM(__credit_cost) AS credit_cost,
  SUM(__funding_income) AS funding_income
FROM (
  /* Read Elements From Semantic Model 'sm_fct_interest_profitability' */ /* Metric Time Dimension 'base_month' */ /* Constrain Time Range to [2025-07-01T00:00:00, 2025-12-31T00:00:00] */ /* Select: [ */ /*   '__interest_income_expense', */ /*   '__funding_cost', */ /*   '__credit_cost', */ /*   '__funding_income', */ /*   'profitability_id__deposit_category', */ /*   'metric_time__month', */ /*   'branch_code', */ /* ] */ /* Select: [ */ /*   '__interest_income_expense', */ /*   '__funding_cost', */ /*   '__credit_cost', */ /*   '__funding_income', */ /*   'profitability_id__deposit_category', */ /*   'metric_time__month', */ /*   'branch_code', */ /* ] */
  SELECT
    DATE_TRUNC('MONTH', 기준월) AS metric_time__month,
    점코드 AS branch_code,
    구분 AS profitability_id__deposit_category,
    신용프리미엄금액 + 자본비용 + 산업리스크프리미엄금액 AS __credit_cost,
    결산기준내부금리이자 + 신용보증출연금 + 교육세 + 유동성프리미엄금액 AS __funding_cost,
    결산기준내부금리이자 + 유동성프리미엄금액 - 예금보험료 - 지준기회비용 + 보상금액 AS __funding_income,
    FIS최종순계이자 AS __interest_income_expense
  FROM (
    WITH source AS (
      SELECT
        *
      FROM (
        SELECT
          기준년월,
          관리회계부점코드,
          통합관리계정과목코드,
          FIS최종순계이자,
          결산기준내부금리이자,
          신용보증출연금,
          교육세,
          유동성프리미엄금액,
          신용프리미엄금액,
          자본비용,
          산업리스크프리미엄금액,
          예금보험료,
          지준기회비용,
          보상금액
        FROM INST1.TSMANESTZ
      )
    )
    SELECT
      COALESCE(기준년월, '') || '-' || COALESCE(관리회계부점코드, '') || '-' || COALESCE(통합관리계정과목코드, '') AS 실적ID,
      기준년월,
      CAST(STRPTIME(기준년월, '%Y%m') AS DATE) AS 기준월,
      관리회계부점코드 AS 점코드,
      통합관리계정과목코드 AS 계정과목코드,
      CASE
        WHEN 통합관리계정과목코드 = 'L000000E02000'
        THEN '핵심예금'
        WHEN 통합관리계정과목코드 = 'L000000E01000'
        THEN 'MMDA'
        WHEN 통합관리계정과목코드 = 'L000000D02000'
        THEN '저축성예금'
        WHEN 통합관리계정과목코드 = 'L000000C02000'
        THEN '외화예금'
        WHEN 통합관리계정과목코드 = 'L000000D03000'
        THEN '시장성예금'
        ELSE '기타'
      END AS 구분,
      FIS최종순계이자,
      결산기준내부금리이자,
      신용보증출연금,
      교육세,
      유동성프리미엄금액,
      신용프리미엄금액,
      자본비용,
      산업리스크프리미엄금액,
      예금보험료,
      지준기회비용,
      보상금액
    FROM source
    WHERE
      관리회계부점코드 IN (
        SELECT
          부점코드
        FROM (
          SELECT
            부점코드,
            부점명,
            부점구분,
            권한코드,
            권한명
          FROM INST1.TETAACD40
        )
        WHERE
          부점구분 IN ('03', '04', '09', '10', '20', '21', '24', '25', '26')
      )
      AND 통합관리계정과목코드 IN (
        'L000000E02000',
        'L000000E01000',
        'L000000D02000',
        'L000000C02000',
        'L000000D03000'
      )
  ) AS sm_fct_interest_profitability_src_10000
  WHERE
    DATE_TRUNC('MONTH', 기준월) BETWEEN '2025-07-01' AND '2025-12-31'
) AS subq_8
GROUP BY
  metric_time__month,
  branch_code,
  profitability_id__deposit_category
ORDER BY
  metric_time__month,
  branch_code,
  profitability_id__deposit_category
LIMIT 20
