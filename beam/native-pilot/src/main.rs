use anyhow::{Context, Result, anyhow, bail, ensure};
use reliquary_memory::{
    ActivePhyRecall, ConfiguredRuntime, Gateway, HostCredentialBinding, HostedInferenceIdentity,
    Instance, OwnerGrant, OwnerId, OwnerKind, ProductError, ProductErrorKind, RelDependencyScope,
    ReliquaryConfig, StandaloneOperation, TrustedHostAdmission,
};
use reliquary_switchboard::{
    CompletionUsage, ConfigFile, CredentialId, DecisionConsumer, GeneralEndpoint,
    GeneralEndpointError, GeneralModelEndpoint, GeneralRoute, GeneralTool, ModelProvider,
    ModelRoute, ModelSlot, ResolvedEmbeddingRoute,
};
use serde::Deserialize;
use serde_json::{Value, json};
use std::{
    fs,
    io::Write,
    path::{Path, PathBuf},
    sync::{
        Arc, Mutex,
        atomic::{AtomicUsize, Ordering},
    },
    thread,
    time::{Instant, SystemTime, UNIX_EPOCH},
};

mod query_trial;
use query_trial::{QueryEndpoint, QueryTrial};

const TOOL: &str = "memory_context_retrieval";
const SYSTEM_PROMPT: &str = "Answer the user's question about their conversation history. Call \
    memory_context_retrieval before answering. Use the conversation evidence it returns and say \
    when the evidence is insufficient.";

#[derive(Deserialize)]
struct Plan {
    history: String,
    rel: PathBuf,
    phy: PathBuf,
    config: PathBuf,
    answer_model: String,
    answer_instructions: Option<String>,
    context_models: Vec<String>,
    credentials: Vec<String>,
    probes: Vec<Probe>,
    query_trial: Option<QueryTrial>,
    #[serde(default)]
    track_answer_tokens: bool,
}

#[derive(Deserialize)]
struct Probe {
    id: String,
    category: String,
    question: String,
}

struct Owners {
    instance: Instance,
    rel: OwnerId,
    phy: OwnerId,
}

impl Owners {
    fn open(plan: &Plan) -> Result<Self> {
        let gateway = Gateway::new();
        let rel = gateway.mount_owner_path(&plan.rel, OwnerKind::Rel, false, None)?;
        let phy = gateway.mount_owner_path(&plan.phy, OwnerKind::Phylactery, false, None)?;
        let token = format!("local-beam-pilot-{rel}-{}", std::process::id());
        let (admission, _) = TrustedHostAdmission::new([HostCredentialBinding::new(
            "beam-pilot",
            &token,
            [OwnerGrant::ViewRel(rel), OwnerGrant::ViewPhylactery(phy)],
        )])
        .install(&gateway)?;
        let instance = admission.authenticate(&token)?;
        Ok(Self { instance, rel, phy })
    }

    fn require_archive(&self, history: &str) -> Result<()> {
        ensure!(
            !self
                .instance
                .current_archive_vector_generations(self.rel)?
                .is_empty(),
            "{history} needs an Archive vector generation at its current source cut"
        );
        Ok(())
    }

    fn recall(&self, question: &str, runtime: &ConfiguredRuntime) -> Result<Value> {
        let time_ns = SystemTime::now()
            .duration_since(UNIX_EPOCH)?
            .as_nanos()
            .try_into()?;
        Ok(self.instance.standalone_operation(
            self.rel,
            Some(ActivePhyRecall::new(self.phy)),
            RelDependencyScope::All,
            Some(runtime),
            StandaloneOperation::Context {
                question: question.to_owned(),
                earlier: Vec::new(),
                unavailable_packages: 0,
                request_time_ns: time_ns,
                calendar_zone: "UTC".into(),
            },
            || true,
        )?)
    }
}

struct RecordingEndpoint {
    endpoint: Arc<dyn GeneralEndpoint>,
    context_instructions: Option<String>,
    calls: Mutex<Vec<Value>>,
}

impl GeneralEndpoint for RecordingEndpoint {
    fn model(&self) -> &str {
        self.endpoint.model()
    }

    fn complete_json(
        &self,
        system: &str,
        input: &str,
        schema_name: &str,
        schema: &Value,
    ) -> Result<Value, GeneralEndpointError> {
        let started = Instant::now();
        let instructions;
        let system = if let Some(extra) = &self.context_instructions {
            instructions = format!("{system}\n\n{extra}");
            &instructions
        } else {
            system
        };
        let result = self
            .endpoint
            .complete_json(system, input, schema_name, schema);
        let mut entry = json!({
            "schema": schema_name, "elapsed_ms": started.elapsed().as_millis(),
            "input": serde_json::from_str::<Value>(input).unwrap_or_else(|_| json!(input)),
        });
        match &result {
            Ok(value) => entry["output"] = value.clone(),
            Err(error) => {
                entry["error"] = json!(error.to_string());
                entry["provider_status"] = json!(provider_status(error));
            }
        }
        self.calls.lock().expect("trace lock").push(entry);
        result
    }
}

fn provider_status(error: &GeneralEndpointError) -> Option<u16> {
    match error {
        GeneralEndpointError::Backpressure { .. } => Some(429),
        GeneralEndpointError::HttpStatus(status) => Some(*status),
        _ => None,
    }
}

fn route(model: &str, credential: &str) -> Result<ModelRoute> {
    Ok(ModelRoute::General(GeneralRoute {
        endpoint: GeneralModelEndpoint {
            provider: ModelProvider::OpenAiCodex,
            model: model.to_owned(),
            url: String::new(),
            credential_id: CredentialId::new(credential)?,
        },
        reasoning_effort: Some("low"),
    }))
}

fn endpoints(
    plan: &Plan,
    model: &str,
    credential: &str,
) -> Result<(
    Arc<dyn GeneralEndpoint>,
    Arc<RecordingEndpoint>,
    ConfiguredRuntime,
    Option<Arc<QueryEndpoint>>,
)> {
    let answer_route = route(&plan.answer_model, credential)?;
    let mut config = ConfigFile::open(&plan.config)?;
    config.set_model(ModelSlot::General, &answer_route)?;
    config.set_model(ModelSlot::MemoryContext, &route(model, credential)?)?;
    if plan.query_trial.as_ref().is_some_and(|trial| trial.decision_model.is_none()) {
        config.clear_model(ModelSlot::MemoryRetrievalDecision);
        config.clear_model(ModelSlot::GeneralDecision);
    }
    let routes = config.bind_without_completion_limits()?;
    let answer = routes.general_endpoint().context("Answer route missing")?;
    let context = Arc::new(RecordingEndpoint {
        endpoint: routes
            .memory_context_endpoint()
            .context("Context route missing")?,
        context_instructions: plan.query_trial.as_ref().map(|trial| trial.context_instructions.clone()),
        calls: Mutex::new(Vec::new()),
    });
    let mut retrieval = ReliquaryConfig::open(&plan.config)?;
    retrieval.set_model(ModelSlot::General, &answer_route)?;
    let (runtime, query) = if let Some(trial) = &plan.query_trial {
        ensure!(
            retrieval.retrieval() == Default::default(),
            "Query comparison requires the baseline retrieval settings of the hosted runtime"
        );
        let embedding = ResolvedEmbeddingRoute::from_path(&plan.config)?
            .context("The baseline embedding route is missing")?;
        let decision = routes
            .decision_endpoint(DecisionConsumer::MemoryRetrieval)
            .context("The Memory Retrieval Decision route is missing")?;
        let provider = if let Some(expected) = &trial.decision_model {
            ensure!(
                matches!(config.model(ModelSlot::MemoryRetrievalDecision)?,
                    Some(ModelRoute::Decision(route)) if route.model == expected.as_str())
                    && decision.model() == expected.as_str(),
                "The dedicated Memory Retrieval Decision slot must bind {expected}"
            );
            "openrouter"
        } else {
            ensure!(decision.model() == answer.model(), "Expected General Decision fallback");
            "openai-codex"
        };
        let query = Arc::new(QueryEndpoint::new(trial.selection.clone(), decision, provider));
        let identity = HostedInferenceIdentity::new(
            query.provider(),
            query.model(),
            embedding.provider,
            embedding.endpoint.model().context("The embedding model is missing")?,
            embedding.endpoint.dimensions(),
            embedding.input_semantics,
            embedding.endpoint.normalization(),
        )?;
        (
            ConfiguredRuntime::hosted(query.clone(), embedding.endpoint, identity)?,
            Some(query),
        )
    } else {
        (retrieval.configured_runtime_without_completion_limits()?, None)
    };
    Ok((answer, context.clone(), runtime.with_memory_context_endpoint(context), query))
}

fn attempt(
    plan: &Plan,
    owners: &Owners,
    probe: &Probe,
    model: &str,
    credential: &str,
    usage_path: Option<&Path>,
) -> Result<Value> {
    let start = Instant::now();
    let (answer, context, runtime, query) = endpoints(plan, model, credential)?;
    let mut recalls = Vec::new();
    let mut observed_status = None;
    let instructions;
    let system_prompt = if let Some(extra) = &plan.answer_instructions {
        instructions = format!("{SYSTEM_PROMPT}\n\n{extra}");
        &instructions
    } else {
        SYSTEM_PROMPT
    };
    let schema = json!({"type":"object", "additionalProperties":false, "required":["answer"],
                         "properties":{"answer":{"type":"string"}}});
    let tool_schema = json!({"type":"object", "additionalProperties":false, "required":["question"],
        "properties":{"question":{"type":"string", "description":"Question to investigate in the conversation history"}}});
    let tool = GeneralTool {
        name: TOOL,
        max_results: usize::MAX,
        max_input_bytes: usize::MAX,
        schema: &tool_schema,
    };
    let description = "Ask Reliquary to investigate earlier conversation history. Returns sourced claims, evidence references and gaps.";
    let mut recall = |arguments: Value| {
        let query = arguments["question"].as_str().unwrap_or_default();
        let mut calls = context.calls.lock().expect("trace lock");
        let prior = calls.len();
        drop(calls);
        let recall_started = Instant::now();
        let result = owners.recall(query, &runtime);
        calls = context.calls.lock().expect("trace lock");
        let trace = calls[prior..].to_vec();
        drop(calls);
        let mut receipt = json!({"question":query, "elapsed_ms":recall_started.elapsed().as_millis(),
                                     "model_requests":trace});
        let result = match result {
            Ok(package)
                if package["package_id"]
                    .as_str()
                    .is_some_and(|id| !id.is_empty()) =>
            {
                receipt["package"] = package.clone();
                Ok(package)
            }
            Ok(_) => Err(GeneralEndpointError::InvalidResponse(
                "native memory context package missing",
            )),
            Err(error)
                if error
                    .downcast_ref::<ProductError>()
                    .is_some_and(|error| error.kind() == ProductErrorKind::InvalidInput) =>
            {
                let message = error.to_string();
                receipt["error"] = json!(message);
                Ok(json!({
                    "error": message,
                    "instruction": "Correct the question and call memory_context_retrieval again before answering."
                }))
            }
            Err(error) => {
                observed_status = trace
                    .iter()
                    .rev()
                    .find_map(|step| step["provider_status"].as_u64());
                receipt["error"] = json!(error.to_string());
                Err(GeneralEndpointError::Failure(error.to_string()))
            }
        };
        recalls.push(receipt);
        result
    };
    let result = if let Some(path) = usage_path {
        fs::create_dir_all(path.parent().context("Missing token ledger directory")?)?;
        let mut ledger = fs::OpenOptions::new()
            .append(true)
            .create(true)
            .open(path)?;
        let mut observe = |usage: CompletionUsage| {
            let entry = json!({"history":plan.history, "probe_id":probe.id,
                "model":plan.answer_model, "credential":credential, "usage":usage});
            let mut line = serde_json::to_vec(&entry).expect("serializable token receipt");
            line.push(b'\n');
            ledger
                .write_all(&line)
                .and_then(|()| ledger.sync_data())
                .map_err(|error| {
                    GeneralEndpointError::Failure(format!(
                        "Failed to persist answer token receipt: {error}"
                    ))
                })
        };
        answer.complete_json_with_required_tool_and_usage(
            system_prompt,
            &probe.question,
            "beam_answer",
            &schema,
            tool,
            description,
            &mut recall,
            &mut observe,
        )
    } else {
        answer.complete_json_with_required_tool(
            system_prompt,
            &probe.question,
            "beam_answer",
            &schema,
            tool,
            description,
            &mut recall,
        )
    };
    let mut row = json!({"credential": credential, "elapsed_ms":start.elapsed().as_millis(),
                         "memory_calls": recalls});
    if let Some(query) = query {
        let decisions = query.calls();
        let rate_limited = decisions
            .iter()
            .any(|decision| decision["provider_status"] == 429);
        row["query_model"] = json!(query.model());
        row["query_decisions"] = json!(decisions);
        if rate_limited {
            row["error"] = json!("Memory Retrieval Decision provider returned HTTP 429");
            row["provider_status"] = json!(429);
            return Ok(row);
        }
    }
    match result {
        Ok(value) if recalls.iter().any(|receipt| receipt["package"].is_object()) => {
            if let Some(content) = value["answer"]
                .as_str()
                .filter(|answer| !answer.trim().is_empty())
            {
                row["llm_response"] = json!(content);
            } else {
                row["error"] = json!("Answering model returned no final answer");
            }
        }
        Ok(_) => row["error"] = json!("No completed memory retrieval"),
        Err(error) => {
            row["error"] = json!(error.to_string());
            row["provider_status"] =
                json!(provider_status(&error).map(u64::from).or(observed_status));
        }
    }
    Ok(row)
}

fn run_probe(
    plan: &Plan,
    owners: &Owners,
    probe: &Probe,
    model: &str,
    preferred: &AtomicUsize,
    root: &Path,
) -> Value {
    let usage_path = plan.track_answer_tokens.then(|| {
        root.join("answer-token-usage")
            .join(model)
            .join(format!("{}.jsonl", probe.id))
    });
    let mut attempts = Vec::new();
    let first = preferred.load(Ordering::Acquire);
    for index in first..plan.credentials.len() {
        let credential = &plan.credentials[index];
        let trial = attempt(
            plan,
            owners,
            probe,
            model,
            credential,
            usage_path.as_deref(),
        )
        .unwrap_or_else(|error| json!({"credential":credential, "error":format!("{error:#}")}));
        let completed = trial["llm_response"].is_string();
        let provider_status = trial["provider_status"].as_u64();
        attempts.push(trial);
        if completed || !matches!(provider_status, Some(400 | 401 | 403 | 404 | 429)) {
            break;
        }
        if provider_status == Some(429) && index + 1 < plan.credentials.len() {
            preferred.store(index + 1, Ordering::Release);
            println!(
                "Provider rate limited {credential}. Continuing with {}.",
                plan.credentials[index + 1]
            );
        }
    }
    let result = attempts.last().cloned().unwrap_or(Value::Null);
    json!({"history":plan.history,"context_model":model,"answer_model":plan.answer_model,
           "probe_id":probe.id,"category":probe.category,"question":probe.question,
           "llm_response":result["llm_response"],"error":result["error"],"attempts":attempts})
}

fn save(path: &Path, result: &Value) -> Result<()> {
    fs::create_dir_all(path.parent().context("Missing result directory")?)?;
    let pending = path.with_extension("pending.json");
    fs::write(&pending, serde_json::to_vec_pretty(result)?)?;
    fs::rename(pending, path)?;
    Ok(())
}

fn main() -> Result<()> {
    let mut args = std::env::args_os().skip(1).peekable();
    let path = PathBuf::from(
        args.next()
            .context("Usage: beam-context-pilot PLAN [WORKERS] [LIMIT] or PLAN --check-archive")?,
    );
    let plan: Plan = serde_json::from_slice(&fs::read(&path)?)?;
    if args
        .next_if(|argument| argument == "--check-archive")
        .is_some()
    {
        ensure!(
            args.next().is_none(),
            "Unexpected arguments after --check-archive"
        );
        return Owners::open(&plan)?.require_archive(&plan.history);
    }
    if args
        .next_if(|argument| argument == "--probe-routes")
        .is_some()
    {
        for model in &plan.context_models {
            let credential = plan.credentials.first().context("Missing credential")?;
            let (_, endpoint, _, _) = endpoints(&plan, model, credential)?;
            let result = endpoint.complete_json(
                "Return a JSON object matching the supplied schema.",
                "Set ok to true.",
                "probe",
                &json!({"type":"object", "required":["ok"], "additionalProperties":false,
                    "properties":{"ok":{"type":"boolean"}}}),
            );
            println!("{model} synthetic probe {result:?}");
        }
        return Ok(());
    }
    let arg = |value: Option<std::ffi::OsString>| -> Result<usize> {
        value
            .context("Missing number")?
            .into_string()
            .map_err(|_| anyhow!("Invalid number"))?
            .parse()
            .context("Invalid number")
    };
    let workers = args
        .next()
        .map(|value| arg(Some(value)))
        .transpose()?
        .unwrap_or(1);
    let limit = args
        .next()
        .map(|value| arg(Some(value)))
        .transpose()?
        .unwrap_or(usize::MAX);
    if !(1..=2).contains(&workers) || limit == 0 || args.next().is_some() {
        bail!("Choose one or two workers and a positive probe limit");
    }
    let root = path.parent().context("Plan must have a parent directory")?;
    if plan.credentials.is_empty() || plan.context_models.is_empty() || plan.probes.is_empty() {
        bail!("Plan requires probes, Context models and credentials");
    }
    let owners = Owners::open(&plan)?;
    owners.require_archive(&plan.history)?;
    let mut jobs = Vec::new();
    for probe in &plan.probes {
        for model in &plan.context_models {
            let path = root
                .join("records")
                .join(model)
                .join(format!("{}.json", probe.id));
            if !path.exists() {
                jobs.push((probe, model, path));
            }
        }
    }
    jobs.truncate(limit);
    let next_job = AtomicUsize::new(0);
    let preferred = AtomicUsize::new(0);
    println!(
        "{} pending trials on {} with {workers} worker(s)",
        jobs.len(),
        plan.history
    );
    thread::scope(|scope| -> Result<()> {
        let handles: Vec<_> = (0..workers)
            .map(|_| {
                scope.spawn(|| -> Result<()> {
                    while let Some((probe, model, path)) =
                        jobs.get(next_job.fetch_add(1, Ordering::Relaxed))
                    {
                        println!("Started {model} {}", probe.id);
                        let row = run_probe(&plan, &owners, probe, model, &preferred, root);
                        save(path, &row)?;
                        let status = if row["llm_response"].is_string() {
                            "answered"
                        } else {
                            "failed"
                        };
                        println!("Finished {model} {} {status}", probe.id);
                    }
                    Ok(())
                })
            })
            .collect();
        for handle in handles {
            handle
                .join()
                .map_err(|_| anyhow!("Pilot worker panicked"))??;
        }
        Ok(())
    })
}
