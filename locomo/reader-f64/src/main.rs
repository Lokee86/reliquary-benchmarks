use anyhow::{Context, Result, anyhow};
use reliquary_memory::{
    Cva, EmbeddingEndpoint, EmbeddingEndpointError, EmbeddingEndpointF64, EmbeddingMode,
    ModelSwitchboard, OpenAiReadyEmbeddingEndpoint, ReliquaryConfig, RetrievalConfig,
    VectorNormalization,
};
use serde::{Deserialize, Serialize};
use std::collections::{HashMap, HashSet};
use std::fs::File;
use std::io::{BufRead, BufReader, BufWriter, Write};
use std::path::{Path, PathBuf};
use std::sync::Mutex;

#[derive(Deserialize)]
struct Question {
    id: String,
    sample_id: String,
    question_index: usize,
    question: String,
    answer: String,
    category: u8,
    evidence: Vec<String>,
}

#[derive(Serialize)]
struct EvidenceTurn {
    node_id: String,
    role: String,
    timestamp_ns: i64,
    content: String,
}

#[derive(Serialize)]
struct Hit {
    rank: usize,
    fragment_id: String,
    combined_score: f64,
    lexical_score: f64,
    semantic_score: f64,
    turns: Vec<EvidenceTurn>,
}

#[derive(Serialize)]
struct ResultRow {
    id: String,
    sample_id: String,
    question_index: usize,
    question: String,
    answer: String,
    category: u8,
    evidence: Vec<String>,
    retrieved_node_ids: Vec<String>,
    evidence_recall: f64,
    evidence_complete: bool,
    hits: Vec<Hit>,
}

struct Args {
    config: PathBuf,
    cva: PathBuf,
    questions: PathBuf,
    output: PathBuf,
}

struct CachedEndpoint<'a> {
    base: &'a OpenAiReadyEmbeddingEndpoint,
    f32_cache: Mutex<HashMap<String, Vec<f32>>>,
    f64_cache: Mutex<HashMap<String, Vec<f64>>>,
}

impl<'a> CachedEndpoint<'a> {
    fn new(base: &'a OpenAiReadyEmbeddingEndpoint, queries: &[String]) -> Result<Self> {
        let vectors = base.embed_f64(EmbeddingMode::Query, queries)?;
        let mut cache = HashMap::with_capacity(queries.len() + 4);
        for (query, vector) in queries.iter().zip(vectors) {
            cache.insert(Self::key(EmbeddingMode::Query, query), vector);
        }
        Ok(Self {
            base,
            f32_cache: Mutex::new(HashMap::new()),
            f64_cache: Mutex::new(cache),
        })
    }

    fn key(mode: EmbeddingMode, input: &str) -> String {
        let prefix = if mode == EmbeddingMode::Query {
            "Q\0"
        } else {
            "D\0"
        };
        format!("{prefix}{input}")
    }
}

impl EmbeddingEndpoint for CachedEndpoint<'_> {
    fn dimensions(&self) -> u32 {
        self.base.dimensions()
    }
    fn normalization(&self) -> VectorNormalization {
        self.base.normalization()
    }
    fn embed(
        &self,
        mode: EmbeddingMode,
        inputs: &[String],
    ) -> Result<Vec<Vec<f32>>, EmbeddingEndpointError> {
        let keys: Vec<_> = inputs.iter().map(|input| Self::key(mode, input)).collect();
        if let Some(vectors) = {
            let cache = self
                .f32_cache
                .lock()
                .map_err(|_| EmbeddingEndpointError::Failure("f32 probe cache poisoned".into()))?;
            keys.iter()
                .map(|key| cache.get(key).cloned())
                .collect::<Option<Vec<_>>>()
        } {
            return Ok(vectors);
        }
        let vectors = self.base.embed(mode, inputs)?;
        let mut cache = self
            .f32_cache
            .lock()
            .map_err(|_| EmbeddingEndpointError::Failure("f32 probe cache poisoned".into()))?;
        for (key, vector) in keys.into_iter().zip(vectors.iter().cloned()) {
            cache.insert(key, vector);
        }
        Ok(vectors)
    }
}

impl EmbeddingEndpointF64 for CachedEndpoint<'_> {
    fn embed_f64(
        &self,
        mode: EmbeddingMode,
        inputs: &[String],
    ) -> Result<Vec<Vec<f64>>, EmbeddingEndpointError> {
        let keys: Vec<_> = inputs.iter().map(|input| Self::key(mode, input)).collect();
        if let Some(vectors) = {
            let cache = self
                .f64_cache
                .lock()
                .map_err(|_| EmbeddingEndpointError::Failure("f64 query cache poisoned".into()))?;
            keys.iter()
                .map(|key| cache.get(key).cloned())
                .collect::<Option<Vec<_>>>()
        } {
            return Ok(vectors);
        }
        let vectors = self.base.embed_f64(mode, inputs)?;
        let mut cache = self
            .f64_cache
            .lock()
            .map_err(|_| EmbeddingEndpointError::Failure("f64 query cache poisoned".into()))?;
        for (key, vector) in keys.into_iter().zip(vectors.iter().cloned()) {
            cache.insert(key, vector);
        }
        Ok(vectors)
    }
}

fn parse_args() -> Result<Args> {
    let values: Vec<String> = std::env::args().skip(1).collect();
    if values.len() != 8 {
        return Err(anyhow!(
            "usage: reliquary-locomo-reader-f64 --config FILE --cva FILE --questions FILE --output FILE"
        ));
    }
    let get = |name: &str| -> Result<PathBuf> {
        values
            .windows(2)
            .find(|pair| pair[0] == name)
            .map(|pair| PathBuf::from(&pair[1]))
            .ok_or_else(|| anyhow!("missing {name}"))
    };
    Ok(Args {
        config: get("--config")?,
        cva: get("--cva")?,
        questions: get("--questions")?,
        output: get("--output")?,
    })
}

fn load_questions(path: &Path) -> Result<Vec<Question>> {
    BufReader::new(File::open(path)?)
        .lines()
        .map(|line| Ok(serde_json::from_str(&line?)?))
        .collect()
}

fn endpoint(config_path: &Path) -> Result<(RetrievalConfig, OpenAiReadyEmbeddingEndpoint)> {
    let config = ReliquaryConfig::open(config_path)?;
    let retrieval = config.retrieval;
    let switchboard = ModelSwitchboard::new(config.models, config.credentials)?;
    Ok((
        retrieval,
        OpenAiReadyEmbeddingEndpoint::from_switchboard(&switchboard)?.with_batching(16, 16)?,
    ))
}

fn hex32(bytes: &[u8; 32]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

fn main() -> Result<()> {
    let args = parse_args()?;
    let questions = load_questions(&args.questions)?;
    let (retrieval, endpoint) = endpoint(&args.config)?;
    let mut cva = Cva::open(&args.cva)?;
    let profile = cva.establish_compatibility_profile(&endpoint)?;
    let stale = cva
        .current_vector_generation(profile.id)
        .map(|generation| generation.source_archive_version != cva.archive_version())
        .unwrap_or(true);
    if stale {
        cva.build_archive_vector_generation_f64(profile.id, &endpoint)?;
        cva.sync()?;
    }

    let query_texts: Vec<_> = questions.iter().map(|row| row.question.clone()).collect();
    let cached = CachedEndpoint::new(&endpoint, &query_texts)?;
    let mut output = BufWriter::new(File::create(&args.output)?);
    for (question_no, question) in questions.into_iter().enumerate() {
        let candidates =
            cva.search_with_config_f64(profile.id, &cached, &question.question, retrieval)?;
        let mut seen = HashSet::new();
        let mut retrieved_node_ids = Vec::new();
        let mut hits = Vec::new();
        for (index, candidate) in candidates.into_iter().enumerate() {
            let turns = cva
                .fragment_turns(candidate.fragment.id)?
                .into_iter()
                .map(|turn| {
                    if seen.insert(turn.node_id.clone()) {
                        retrieved_node_ids.push(turn.node_id.clone());
                    }
                    EvidenceTurn {
                        node_id: turn.node_id,
                        role: turn.role,
                        timestamp_ns: turn.timestamp_ns,
                        content: turn.content,
                    }
                })
                .collect();
            hits.push(Hit {
                rank: index + 1,
                fragment_id: hex32(&candidate.fragment.id.0),
                combined_score: candidate.combined_score,
                lexical_score: candidate.lexical_score,
                semantic_score: candidate.semantic_score,
                turns,
            });
        }
        let found = question
            .evidence
            .iter()
            .filter(|id| seen.contains(*id))
            .count();
        let recall = if question.evidence.is_empty() {
            1.0
        } else {
            found as f64 / question.evidence.len() as f64
        };
        let row = ResultRow {
            id: question.id,
            sample_id: question.sample_id,
            question_index: question.question_index,
            question: question.question,
            answer: question.answer,
            category: question.category,
            evidence_complete: found == question.evidence.len(),
            evidence_recall: recall,
            evidence: question.evidence,
            retrieved_node_ids,
            hits,
        };
        serde_json::to_writer(&mut output, &row).context("write retrieval row")?;
        output.write_all(b"\n")?;
        if (question_no + 1) % 25 == 0 {
            output.flush()?;
            eprintln!("retrieved {}/{}", question_no + 1, query_texts.len());
        }
    }
    output.flush()?;
    Ok(())
}
