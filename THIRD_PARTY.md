# Third-party material

LongMemEval V1 is an external benchmark. The source dataset is not vendored in this repository.

Recorded source:

- Repository: https://github.com/xiaowu0162/LongMemEval
- Cleaned dataset: https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned
- Paper: https://arxiv.org/abs/2410.10813
- Dataset revision: `98d7416c24c778c2fee6e6f3006e7a073259d48f`
- File: `longmemeval_s_cleaned.json`
- SHA-256: `d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442`

Raw result traces can contain synthetic text originating from the benchmark histories. Users redistributing this repository should review the upstream benchmark's licensing and attribution requirements.

## LoCoMo

LoCoMo is an external benchmark. Its source dataset is not vendored here.

- Repository: https://github.com/snap-research/locomo
- Dataset: `data/locomo10.json`
- Revision used for adapter bring-up: `3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376`
- SHA-256: `79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4`
- Upstream license at that revision: Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0)

The dataset remains outside this repository. Any public or commercial reuse of LoCoMo material should be reviewed against the upstream license and attribution requirements.

## BEAM

The BEAM run artifacts include the evaluated questions, rubric inputs, and retrieved excerpts from the synthetic 100K histories. They use dataset revision `3205395e897e7318c7b094ef4e6047b9b82dbb03` and shard SHA-256 `c0519be25907005ba873c927c50877471d550873039d96c041554d0075a78ace`. [Mohammadta/BEAM dataset](https://huggingface.co/datasets/Mohammadta/BEAM/tree/3205395e897e7318c7b094ef4e6047b9b82dbb03)

## Storage comparison engines

The storage benchmark measures PostgreSQL 18 and SQLite as external database engines. No PostgreSQL or SQLite binaries or source code are redistributed in this repository. Their names and measured outputs are included for comparative reporting.
