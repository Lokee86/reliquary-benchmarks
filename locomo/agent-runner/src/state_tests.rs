use crate::state::{RunIdentity, RunState};
use serde_json::json;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::time::{SystemTime, UNIX_EPOCH};

fn temp_output(name: &str) -> PathBuf {
    let nonce = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    std::env::temp_dir().join(format!(
        "reliquary-locomo-{name}-{}-{nonce}.jsonl",
        std::process::id()
    ))
}

fn identity(shard_index: usize) -> RunIdentity {
    RunIdentity {
        schema_version: 1,
        protocol_version: "test".into(),
        config: "config".into(),
        cva: "archive".into(),
        questions: "questions".into(),
        reader: "reader".into(),
        retriever: "retriever".into(),
        offset: 0,
        shard_index,
        shard_count: 2,
    }
}

fn cleanup(path: &Path) {
    let _ = fs::remove_file(path);
    let _ = fs::remove_file(format!("{}.manifest.json", path.display()));
    let _ = fs::remove_file(format!("{}.errors.jsonl", path.display()));
}

#[test]
fn resumes_completed_rows_without_rewriting_them() {
    let path = temp_output("resume");
    let mut state = RunState::open(&path, &identity(0), true).unwrap();
    state
        .write_success("q1", &json!({"id":"q1","prediction":"ok"}))
        .unwrap();
    drop(state);

    let state = RunState::open(&path, &identity(0), false).unwrap();
    assert!(state.completed.contains("q1"));
    drop(state);
    assert_eq!(fs::read_to_string(&path).unwrap().lines().count(), 1);
    cleanup(&path);
}

#[test]
fn repairs_an_interrupted_trailing_row() {
    let path = temp_output("repair");
    let mut state = RunState::open(&path, &identity(0), true).unwrap();
    state.write_success("q1", &json!({"id":"q1"})).unwrap();
    drop(state);
    OpenOptions::new()
        .append(true)
        .open(&path)
        .unwrap()
        .write_all(b"{\"id\":\"partial")
        .unwrap();

    let state = RunState::open(&path, &identity(0), false).unwrap();
    assert!(state.completed.contains("q1"));
    assert!(!state.completed.contains("partial"));
    drop(state);
    assert_eq!(fs::read_to_string(&path).unwrap().lines().count(), 1);
    cleanup(&path);
}

#[test]
fn refuses_to_mix_different_shards() {
    let path = temp_output("identity");
    drop(RunState::open(&path, &identity(0), true).unwrap());
    let error = RunState::open(&path, &identity(1), false).err().unwrap();
    assert!(error.to_string().contains("resume manifest does not match"));
    cleanup(&path);
}
