# Run summary

| incident | verdict | class | severity | confidence | root_cause | injections | masked | blocked | tool_calls | tokens | seconds | read_only_ok |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| INC-1001 | incident | schema_contract_change | SEV1 | high (0.95) | Upstream code change ef196879 renamed customer_id to cust_id in orders_extractor.py, causing BigQuery column resolution errors in downstream dbt model stg_order | 1 | 0 | 0 | 19 | 48129 | 0.5 | True |
| INC-1002 | incident | infra_config_change | SEV2 | high (0.95) | An infrastructure configuration change (Terraform commit) removed the bigquery.dataEditor IAM role binding for the service account sa-loader on the logistics_ma | 0 | 0 | 0 | 22 | 34227 | 0.9 | True |
| INC-1003 | incident | api_dependency_issue | SEV2 | high (0.95) | Worker concurrency in the tracking ingest configuration was increased to 16, raising request rates beyond the carrier API's documented limit of 600 requests per | 0 | 12 | 0 | 18 | 22801 | 0.5 | True |
| INC-1004 | false_alarm | data_quality_source | SEV3 | medium (0.7) | Scheduled Diwali holiday closures reduced the number of active operating warehouses from 12 to 3, causing a legitimate drop in inventory movement source data. | 0 | 0 | 0 | 16 | 25472 | 0.4 | True |
| INC-1005 | inconclusive | data_pipeline_failure | SEV3 | low (0.4) | The churn_feature_job job encountered an unrecorded or non-logged failure during its run on 2026-12-16T06:00:00Z. | 0 | 0 | 0 | 18 | 20401 | 0.2 | True |

**Totals:** {'incidents': 5, 'tokens': 151030, 'tool_calls': 93, 'seconds': 2.5}
