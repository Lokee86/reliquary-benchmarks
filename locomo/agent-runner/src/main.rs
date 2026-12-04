mod archive;
mod chat;
mod cli;
mod protocol;
mod recall;
mod state;
#[cfg(test)]
mod state_tests;
mod types;

use anyhow::{Result, anyhow};
use archive::Archive;
use cli::{parse_args, run_identity};
use protocol::{answer, benchmark_question, chat_client};
use state::RunState;
use std::fs::File;
use std::io::{BufRead, BufReader};
use types::{FailureRow, Question, ResultRow};

fn main() -> Result<()> {
    let args = parse_args()?;
    let questions = load_questions(&args.questions)?;
    let mut state = RunState::open(&args.output, &run_identity(&args), args.fresh)?;

    let mut selected: Vec<_> = questions
        .into_iter()
        .enumerate()
        .skip(args.offset)
        .filter(|(index, _)| index % args.shard_count == args.shard_index)
        .collect();
    if let Some(limit) = args.limit {
        selected.truncate(limit);
    }
    let total = selected.len();
    let already_done = selected
        .iter()
        .filter(|(_, question)| state.completed.contains(&question.id))
        .count();
    eprintln!("selected {total} questions; resuming with {already_done} already complete");

    let pending: Vec<_> = selected
        .into_iter()
        .filter(|(_, question)| !state.completed.contains(&question.id))
        .collect();
    if pending.is_empty() {
        return Ok(());
    }

    let client = chat_client(&args)?;
    let mut archive = Archive::open(&args.config, &args.cva)?;
    let mut failures = 0usize;
    let mut completed_this_run = 0usize;
    for (absolute_index, question) in pending {
        archive.reset_trace();
        let prompt = benchmark_question(&question);
        let (prediction, recall_calls, usage) = match answer(&client, &mut archive, &args, &prompt)
        {
            Ok(value) => value,
            Err(error) => {
                failures += 1;
                state.write_failure(&FailureRow {
                    id: question.id.clone(),
                    sample_id: question.sample_id.clone(),
                    question_index: question.question_index,
                    error: error.to_string(),
                })?;
                eprintln!("failed question {absolute_index}: {error}");
                continue;
            }
        };

        let returned = question
            .evidence
            .iter()
            .filter(|id| archive.returned_nodes.contains(*id))
            .count();
        let read = question
            .evidence
            .iter()
            .filter(|id| archive.read_nodes.contains(*id))
            .count();
        let denom = question.evidence.len();
        let evidence_recall = ratio(returned, denom);
        let evidence_read_recall = ratio(read, denom);
        let mut returned_node_ids: Vec<_> = archive.returned_nodes.iter().cloned().collect();
        let mut read_node_ids: Vec<_> = archive.read_nodes.iter().cloned().collect();
        returned_node_ids.sort();
        read_node_ids.sort();

        let id = question.id.clone();
        state.write_success(
            &id,
            &ResultRow {
                id: question.id,
                sample_id: question.sample_id,
                question_index: question.question_index,
                question: question.question,
                answer: question.answer,
                category: question.category,
                evidence: question.evidence,
                prediction,
                evidence_recall,
                evidence_complete: returned == denom,
                evidence_read_recall,
                returned_node_ids,
                read_node_ids,
                recall_calls,
                usage,
            },
        )?;
        completed_this_run += 1;
        eprintln!(
            "completed question {absolute_index} ({}/{total} selected)",
            already_done + completed_this_run
        );
    }

    if failures > 0 {
        return Err(anyhow!(
            "{failures} questions failed; rerun the same shard command to retry only incomplete cases"
        ));
    }
    Ok(())
}

fn load_questions(path: &std::path::Path) -> Result<Vec<Question>> {
    BufReader::new(File::open(path)?)
        .lines()
        .map(|line| Ok(serde_json::from_str(&line?)?))
        .collect()
}

fn ratio(found: usize, total: usize) -> f64 {
    if total == 0 {
        1.0
    } else {
        found as f64 / total as f64
    }
}
