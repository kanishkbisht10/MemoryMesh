# MemoryMesh v3.1 Pre-Fix Dev Failure Audit (`benchmark_v2/dev`)

## 1. MemoryMesh Dev Failures (7 / 70)

| Question ID | Category | Cause Label | Question | Predicted | Root Cause |
|---|---|---|---|---|---|
| dev_q25 | context_coexist | `wrong_decision` | Which endpoint region does TokenIssuer serve in eu-west? | `Disputed for TokenIssuer endpoint_region [global]: eu-west (sourc` | Region value ('us-east'/'eu-west') was not parsed as context, causing false DISPUTED in global. |
| dev_q34 | equal_reliability_dispute | `answer_rendering` | Is TokenIssuer ownership settled or disputed? | `unknown: no verified memory found matching this query and time/co` | Relevance filter rejected 'owner' node for question phrasing 'ownership settled or disputed?'. |
| dev_q37 | out_of_order | `answer_rendering` | Does EdgeProxy use Memcached? | `unknown: no verified memory found matching this query and time/co` | Query 'Does EdgeProxy use Memcached?' lacked keyword 'cache', so active 'Redis 7.2' hit was filtered out. |
| dev_q41 | multi_claim | `extraction_miss` | What metrics port does ServerWest use now? | `ServerWest metrics_port: 9100 [global] (status: current, valid: 2` | Deterministic extractor missed 'ServerWest updated metrics port to 9200' verb-before-attribute phrasing. |
| dev_q65 | unanswerable_disputed | `abstention_error` | What was EdgeProxy cache backend before January 10? | `EdgeProxy python_version: Python 3.10 [global] (status: historica` | Returned 'EdgeProxy python_version' at as_of when query asked about missing 'cache backend'. |
| dev_q68 | distractors | `extraction_miss` | What Python version does StagingSandbox run? | `unknown: no verified memory found matching this query and time/co` | Context stripper didn't strip trailing 'for legacy tests', causing python_version regex miss. |
| dev_q69 | distractors | `extraction_miss` | What database engine does LegacyArchiver use in archive? | `unknown: no verified memory found matching this query and time/co` | No deterministic shorthand rule for '<Subj> uses PostgreSQL 11' without 'database engine' label. |

## 2. Baseline `Hit@5` & Raw-Chunk Grading Audit (First 10 Failing `StrongRAG` Questions)

Old regex `(?![a-z0-9.])` rejected trailing sentence periods (e.g., `'5671.'`, `'PostgreSQL 16.'`) in raw baseline chunks:

| Question ID | Old Graded Correct | Re-Graded With Sentence-Period Fix | StrongRAG Chunk Returned | Expected |
|---|---:|---:|---|---|
| dev_q01 | False | True | `OrderQueue port updated to 5671.` | `['5671']` |
| dev_q02 | False | True | `CatalogDB backup window changed to 04:00 UTC.` | `['04:00 UTC']` |
| dev_q03 | False | True | `EdgeProxy upgraded to Python 3.11.` | `['3.11']` |
| dev_q04 | False | True | `OrderQueue uses port 5672.` | `['5672']` |
| dev_q05 | False | True | `CatalogDB backup window is 02:00 UTC.` | `['02:00 UTC']` |
| dev_q06 | False | True | `CatalogDB database engine upgraded to PostgreSQL 16.` | `['PostgreSQL 16']` |
| dev_q07 | False | True | `CatalogDB database engine upgraded to PostgreSQL 14.` | `['PostgreSQL 14']` |
| dev_q08 | False | True | `CatalogDB database engine migrated to PostgreSQL 15.` | `['PostgreSQL 15']` |
| dev_q09 | False | True | `EdgeProxy max workers scaled to 32.` | `['32']` |
| dev_q10 | False | True | `EdgeProxy max workers increased to 16.` | `['16']` |
