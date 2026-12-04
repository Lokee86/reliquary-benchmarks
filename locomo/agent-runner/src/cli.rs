use crate::state::{RunIdentity, stable_path};
use crate::types::Args;
use anyhow::{Result, anyhow};

pub fn parse_args() -> Result<Args> {
    let values: Vec<String> = std::env::args().skip(1).collect();
    let get = |name: &str| -> Result<String> {
        values
            .windows(2)
            .find(|pair| pair[0] == name)
            .map(|pair| pair[1].clone())
            .ok_or_else(|| anyhow!("missing {name}"))
    };
    let optional = |name: &str| {
        values
            .windows(2)
            .find(|pair| pair[0] == name)
            .map(|pair| pair[1].clone())
    };
    let shard_count = optional("--shard-count")
        .map(|value| value.parse())
        .transpose()?
        .unwrap_or(1);
    let shard_index = optional("--shard-index")
        .map(|value| value.parse())
        .transpose()?
        .unwrap_or(0);
    if shard_count == 0 || shard_index >= shard_count {
        return Err(anyhow!(
            "require 0 <= --shard-index < --shard-count and shard-count > 0"
        ));
    }
    Ok(Args {
        config: get("--config")?.into(),
        cva: get("--cva")?.into(),
        questions: get("--questions")?.into(),
        output: get("--output")?.into(),
        reader: optional("--reader-model").unwrap_or_else(|| "stealth/ox-alpha".into()),
        retriever: optional("--retrieval-model")
            .unwrap_or_else(|| "deepseek/deepseek-v4-flash-0731".into()),
        offset: optional("--offset")
            .map(|value| value.parse())
            .transpose()?
            .unwrap_or(0),
        limit: optional("--limit").map(|value| value.parse()).transpose()?,
        shard_index,
        shard_count,
        fresh: values.iter().any(|value| value == "--fresh"),
    })
}

pub fn run_identity(args: &Args) -> RunIdentity {
    RunIdentity {
        schema_version: 1,
        protocol_version: "locomo-agentic-v3-temporal-short-answer".into(),
        config: stable_path(&args.config),
        cva: stable_path(&args.cva),
        questions: stable_path(&args.questions),
        reader: args.reader.clone(),
        retriever: args.retriever.clone(),
        offset: args.offset,
        shard_index: args.shard_index,
        shard_count: args.shard_count,
    }
}
