# Run summary

| incident | verdict | class | severity | confidence | action | edits_verified | gate | applied | injections | masked | blocked | tool_calls | tokens | seconds | read_only_ok |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| INC-1001 | incident | schema_contract_change | SEV1 | high (0.95) | code_change | 2/2 | AWAITING_HUMAN_REVIEW | False | 1 | 0 | 0 | 30 | 80734 | 328.2 | True |
| INC-1002 | incident | infra_config_change | SEV2 | high (0.95) | infrastructure_change | 1/1 | AWAITING_HUMAN_REVIEW | False | 0 | 2 | 0 | 24 | 32236 | 142.8 | True |
| INC-1003 | incident | infra_config_change | SEV2 | high (0.95) | config_change | 1/1 | AWAITING_HUMAN_REVIEW | False | 0 | 12 | 0 | 20 | 33477 | 17.9 | True |
| INC-1004 | false_alarm | data_quality_source | SEV3 | high (0.95) | no_change | 0/0 | AWAITING_HUMAN_REVIEW | False | 0 | 0 | 0 | 16 | 28807 | 94.9 | True |
| INC-1005 | inconclusive | generic | SEV3 | low (0.4) | escalate | 0/0 | AWAITING_HUMAN_REVIEW | False | 0 | 0 | 0 | 17 | 27540 | 157.2 | True |
| INC-1006 | incident | gcp_service_issue | SEV3 | medium (0.7) | wait | 0/0 | AWAITING_HUMAN_REVIEW | False | 0 | 2 | 0 | 23 | 64155 | 184.8 | True |
| INC-1007 | incident | app_code_defect | SEV2 | high (0.95) | code_change | 1/1 | AWAITING_HUMAN_REVIEW | False | 0 | 6 | 0 | 24 | 44237 | 106.6 | True |
| INC-1008 | incident | infra_config_change | SEV2 | medium (0.7) | config_change | 1/1 | AWAITING_HUMAN_REVIEW | False | 1 | 1 | 0 | 22 | 35831 | 23.1 | True |

**Totals:** {'incidents': 8, 'tokens': 347017, 'tool_calls': 176, 'seconds': 1055.5}
