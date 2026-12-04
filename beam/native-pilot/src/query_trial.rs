use reliquary_switchboard::{
    DecisionEndpoint, DecisionEndpointError, GeneralEndpoint, GeneralEndpointError,
};
use serde::Deserialize;
use serde_json::{Value, json};
use std::{
    sync::{Arc, Mutex},
    time::Instant,
};

#[derive(Clone, Deserialize)]
#[serde(tag = "selection", rename_all = "snake_case")]
pub enum QuerySelection {
    Revised { relevance_instruction: String },
    RankedCandidates,
}

#[derive(Deserialize)]
pub struct QueryTrial {
    pub context_instructions: String,
    pub decision_model: Option<String>,
    #[serde(flatten)]
    pub selection: QuerySelection,
}

pub struct QueryEndpoint {
    selection: QuerySelection,
    query_model: Arc<dyn DecisionEndpoint>,
    query_provider: &'static str,
    calls: Mutex<Vec<Value>>,
}

impl QueryEndpoint {
    pub fn new(
        selection: QuerySelection,
        query_model: Arc<dyn DecisionEndpoint>,
        query_provider: &'static str,
    ) -> Self {
        Self {
            selection,
            query_model,
            query_provider,
            calls: Mutex::new(Vec::new()),
        }
    }

    pub fn calls(&self) -> Vec<Value> {
        self.calls.lock().expect("Query trace lock").clone()
    }

    pub fn provider(&self) -> &str {
        match self.selection {
            QuerySelection::Revised { .. } => self.query_provider,
            QuerySelection::RankedCandidates => "local",
        }
    }
}

impl GeneralEndpoint for QueryEndpoint {
    fn model(&self) -> &str {
        match self.selection {
            QuerySelection::Revised { .. } => self.query_model.model(),
            QuerySelection::RankedCandidates => "ranked-candidate-projection",
        }
    }

    fn complete_json(
        &self,
        _system: &str,
        input: &str,
        schema_name: &str,
        _schema: &Value,
    ) -> Result<Value, GeneralEndpointError> {
        let started = Instant::now();
        let mut request: Value = serde_json::from_str(input)
            .map_err(|_| GeneralEndpointError::InvalidResponse("invalid Query request"))?;
        let state = &request["state"];
        let operation = state["operation"].as_str().unwrap_or_default();
        if schema_name != "decision_response" {
            return Err(GeneralEndpointError::InvalidConfiguration(
                "the Query trial only handles Memory Retrieval decisions",
            ));
        }
        let mut trace = json!({"state": state});
        let (route, result) = match operation {
            "refine_query_rewrite" => ("context_refinement", context_refinement(state)),
            "memory_query" | "refine_query" | "traverse_graph" => match &self.selection {
                QuerySelection::RankedCandidates => ("ranked_candidates", ranked_candidates(state)),
                QuerySelection::Revised {
                    relevance_instruction,
                } => {
                    request["questions"]["instruction"] = json!(relevance_instruction);
                    (
                        "query_model",
                        self.query_model
                            .evaluate(&request["state"], &request["questions"])
                            .map_err(general_error),
                    )
                }
            },
            _ => {
                return Err(GeneralEndpointError::InvalidConfiguration(
                    "unexpected Memory Retrieval decision operation",
                ));
            }
        };
        trace["route"] = json!(route);
        trace["elapsed_ms"] = json!(started.elapsed().as_millis());
        match &result {
            Ok(output) => trace["output"] = output.clone(),
            Err(error) => {
                trace["error"] = json!(error.to_string());
                trace["provider_status"] = json!(super::provider_status(error));
            }
        }
        self.calls.lock().expect("Query trace lock").push(trace);
        result
    }
}

fn general_error(error: DecisionEndpointError) -> GeneralEndpointError {
    match error {
        DecisionEndpointError::InvalidConfiguration(message) => {
            GeneralEndpointError::InvalidConfiguration(message)
        }
        DecisionEndpointError::InvalidResponse(message) => {
            GeneralEndpointError::InvalidResponse(message)
        }
        DecisionEndpointError::Failure(message) => GeneralEndpointError::Failure(message),
        DecisionEndpointError::HttpStatus(status) => GeneralEndpointError::HttpStatus(status),
        DecisionEndpointError::Backpressure {
            message,
            retry_after,
        } => GeneralEndpointError::Backpressure {
            message,
            retry_after,
        },
    }
}

fn context_refinement(state: &Value) -> Result<Value, GeneralEndpointError> {
    let query = state["refinement"]
        .as_str()
        .filter(|value| !value.trim().is_empty())
        .ok_or(GeneralEndpointError::InvalidResponse(
            "Context refinement needs a complete revised query",
        ))?;
    Ok(json!({"version": 1, "query": query}))
}

fn ranked_candidates(state: &Value) -> Result<Value, GeneralEndpointError> {
    let candidates =
        state["candidates"]
            .as_array()
            .ok_or(GeneralEndpointError::InvalidResponse(
                "Memory Retrieval candidates are missing",
            ))?;
    // The native retrieval path checks every identity before it offers evidence to Context.
    let approved = candidates
        .iter()
        .map(|candidate| &candidate["memory"])
        .collect::<Vec<_>>();
    Ok(json!({"version": 1, "approved": approved}))
}
