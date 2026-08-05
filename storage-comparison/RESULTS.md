# Results

## Run profile

- Dataset: imported ChatGPT archive represented by one compacted CVA.
- Profile: current logical records with exact encoded vectors.
- Retained working-memory and graph history: excluded.
- Vector encoding: 1,024-dimensional float16 payloads.
- Source scan: one CVA stream fan-out into SQLite and PostgreSQL transactions.

## Storage

| Measurement | Bytes | MiB |
|---|---:|---:|
| CVA file | 112,359,916 | 107.15 |
| SQLite file and allocated pages | 818,679,808 | 780.75 |
| PostgreSQL total database | 426,546,879 | 406.79 |
| PostgreSQL benchmark-schema allocation | 417,497,088 | 398.16 |
| PostgreSQL table bytes | 177,332,224 | 169.12 |
| PostgreSQL index bytes | 74,973,184 | 71.50 |
| Encoded vector payload | 24,725,504 | 23.58 |
| Float32-equivalent vector payload | 49,451,008 | 47.16 |

## Amplification

- SQLite/CVA: **7.29x**.
- PostgreSQL total database/CVA: **3.80x**.
- PostgreSQL benchmark schema/CVA: **3.72x**.
- SQLite/PostgreSQL total database: **1.92x**.
- SQLite/PostgreSQL benchmark schema: **1.96x**.

## Logical population

| Domain | Rows |
|---|---:|
| Conversations | 1,301 |
| Turns | 63,935 |
| Fragments | 12,073 |
| Embeddings | 12,073 |
| Source imports | 1 |
| Source branches | 1,687 |
| Source nodes after branch expansion | 180,043 |
| Source assets | 1,364 |

There were no summaries, working memories, graph edges, or episodes in this source archive at the time of the run.

## Interpretation

The CVA stored the same queryable logical population and exact vector payloads in substantially less persistent space than either relational representation. PostgreSQL was materially more compact than SQLite for this schema. These results measure storage representation only; they do not compare query latency, write amplification, WAL/journal volume, operational complexity, or vector-index performance.
