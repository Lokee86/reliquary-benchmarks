use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::path::PathBuf;

#[derive(Deserialize)]
pub struct Question {
    pub id: String,
    pub sample_id: String,
    pub question_index: usize,
    pub question: String,
    pub answer: String,
    pub category: u8,
    pub evidence: Vec<String>,
}

#[derive(Serialize)]
pub struct ResultRow {
    pub id: String,
    pub sample_id: String,
    pub question_index: usize,
    pub question: String,
    pub answer: String,
    pub category: u8,
    pub evidence: Vec<String>,
    pub prediction: String,
    pub evidence_recall: f64,
    pub evidence_complete: bool,
    pub evidence_read_recall: f64,
    pub returned_node_ids: Vec<String>,
    pub read_node_ids: Vec<String>,
    pub recall_calls: Vec<Value>,
    pub usage: Vec<Value>,
}

#[derive(Serialize)]
pub struct FailureRow {
    pub id: String,
    pub sample_id: String,
    pub question_index: usize,
    pub error: String,
}

pub struct Args {
    pub config: PathBuf,
    pub cva: PathBuf,
    pub questions: PathBuf,
    pub output: PathBuf,
    pub reader: String,
    pub retriever: String,
    pub offset: usize,
    pub limit: Option<usize>,
    pub shard_index: usize,
    pub shard_count: usize,
    pub fresh: bool,
}
