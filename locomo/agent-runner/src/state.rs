use anyhow::{Context, Result, anyhow};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::HashSet;
use std::fs::{self, File, OpenOptions};
use std::io::{BufWriter, Write};
use std::path::{Path, PathBuf};

#[derive(Debug, Serialize, Deserialize, Eq, PartialEq)]
pub struct RunIdentity {
    pub schema_version: u32,
    pub protocol_version: String,
    pub config: String,
    pub cva: String,
    pub questions: String,
    pub reader: String,
    pub retriever: String,
    pub offset: usize,
    pub shard_index: usize,
    pub shard_count: usize,
}

pub struct RunState {
    pub completed: HashSet<String>,
    output: BufWriter<File>,
    errors: BufWriter<File>,
}

impl RunState {
    pub fn open(output: &Path, identity: &RunIdentity, fresh: bool) -> Result<Self> {
        if let Some(parent) = output.parent() {
            fs::create_dir_all(parent)?;
        }
        let manifest = sidecar(output, "manifest.json");
        let errors = sidecar(output, "errors.jsonl");
        if fresh {
            remove_if_exists(output)?;
            remove_if_exists(&manifest)?;
            remove_if_exists(&errors)?;
        }

        if manifest.exists() {
            let prior: RunIdentity = serde_json::from_slice(&fs::read(&manifest)?)?;
            if &prior != identity {
                return Err(anyhow!(
                    "resume manifest does not match this run; use --fresh or a different output path"
                ));
            }
        } else {
            if output.exists() {
                return Err(anyhow!(
                    "output exists without a resume manifest; use --fresh or a different output path"
                ));
            }
            fs::write(&manifest, serde_json::to_vec_pretty(identity)?)?;
        }

        let completed = repair_and_read_completed(output)?;
        let output = BufWriter::new(OpenOptions::new().create(true).append(true).open(output)?);
        let errors = BufWriter::new(OpenOptions::new().create(true).append(true).open(errors)?);
        Ok(Self {
            completed,
            output,
            errors,
        })
    }

    pub fn write_success<T: Serialize>(&mut self, id: &str, row: &T) -> Result<()> {
        serde_json::to_writer(&mut self.output, row)?;
        self.output.write_all(b"\n")?;
        self.output.flush()?;
        self.completed.insert(id.to_owned());
        Ok(())
    }

    pub fn write_failure<T: Serialize>(&mut self, row: &T) -> Result<()> {
        serde_json::to_writer(&mut self.errors, row)?;
        self.errors.write_all(b"\n")?;
        self.errors.flush()?;
        Ok(())
    }
}

pub fn stable_path(path: &Path) -> String {
    fs::canonicalize(path)
        .unwrap_or_else(|_| path.to_path_buf())
        .to_string_lossy()
        .into_owned()
}

fn repair_and_read_completed(path: &Path) -> Result<HashSet<String>> {
    if !path.exists() {
        return Ok(HashSet::new());
    }
    let bytes = fs::read(path)?;
    if bytes.is_empty() {
        return Ok(HashSet::new());
    }

    let last_newline = bytes.iter().rposition(|byte| *byte == b'\n');
    if last_newline != Some(bytes.len() - 1) {
        let tail_start = last_newline.map(|index| index + 1).unwrap_or(0);
        let tail = &bytes[tail_start..];
        if serde_json::from_slice::<Value>(tail).is_ok() {
            OpenOptions::new()
                .append(true)
                .open(path)?
                .write_all(b"\n")?;
        } else {
            OpenOptions::new()
                .write(true)
                .open(path)?
                .set_len(tail_start as u64)?;
        }
    }

    let text = fs::read_to_string(path)?;
    let mut completed = HashSet::new();
    for (line_no, line) in text.lines().enumerate() {
        if line.trim().is_empty() {
            continue;
        }
        let value: Value = serde_json::from_str(line)
            .with_context(|| format!("invalid JSONL at {}:{}", path.display(), line_no + 1))?;
        let id = value
            .get("id")
            .and_then(Value::as_str)
            .ok_or_else(|| anyhow!("result row {}:{} has no id", path.display(), line_no + 1))?;
        if !completed.insert(id.to_owned()) {
            return Err(anyhow!(
                "duplicate completed result id {id} in {}",
                path.display()
            ));
        }
    }
    Ok(completed)
}

fn sidecar(path: &Path, suffix: &str) -> PathBuf {
    PathBuf::from(format!("{}.{}", path.display(), suffix))
}

fn remove_if_exists(path: &Path) -> Result<()> {
    if path.exists() {
        fs::remove_file(path)?;
    }
    Ok(())
}
