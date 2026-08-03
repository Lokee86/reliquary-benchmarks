# Proprietary boundary

This repository is deliberately separated from the Continuity product repository.

Included:

- benchmark methodology and configuration records;
- raw reader answers and tool traces;
- retry, shard, and pilot results;
- grading inputs, outputs, rationales, and adjudications;
- aggregate preparation and ingestion audit metadata;
- standalone reporting and verification scripts.

Excluded:

- all Continuity product source code;
- the private adapter that opened Continuity archives and executed product tools;
- private Go package imports or copied implementation fragments;
- `.cva` archives and other product-specific binary stores;
- API keys, `.env` files, credentials, and local user paths;
- the downloaded LongMemEval dataset and prepared history copies.

The omitted adapter is represented by recorded tool schemas, run configuration, exact tool-call traces, and product revision identifiers. This preserves benchmark auditability without publishing proprietary implementation code.
