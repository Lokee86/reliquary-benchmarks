use reliquary_application::{
    AgenticScope, RetrievalAction, RetrievalConfig, RetrievalTurn,
    evaluate_scoped_snapshot_retrieval,
};
use reliquary_owner_session::{
    FreshnessMemoryId, MemoryId, RelRetrievalSnapshot, RelSession,
    model::{NodeRef, Relation, RelationKind},
};
use reliquary_switchboard::{DecisionEndpoint, DecisionEndpointError};
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};
use std::io::{self, Write};
use std::sync::Mutex;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

fn encode(id: &[u8]) -> String {
    id.iter().map(|byte| format!("{byte:02x}")).collect()
}

fn memory_id(value: &Value) -> Result<MemoryId> {
    let text = value.as_str().ok_or("missing Memory ID")?;
    if text.len() != 64 || !text.as_bytes().iter().all(u8::is_ascii_hexdigit) {
        return Err("invalid Memory ID".into());
    }
    let mut bytes = [0; 32];
    for (i, byte) in bytes.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&text[2 * i..2 * i + 2], 16)?;
    }
    Ok(MemoryId(bytes))
}

fn send(value: &Value) -> Result<()> {
    let mut output = io::stdout().lock();
    serde_json::to_writer(&mut output, value)?;
    output.write_all(b"\n")?;
    output.flush()?;
    Ok(())
}

fn receive() -> Result<Option<Value>> {
    let mut line = String::new();
    if io::stdin().read_line(&mut line)? == 0 {
        return Ok(None);
    }
    Ok(Some(serde_json::from_str(&line)?))
}

struct QueryDecision(Mutex<()>);

impl DecisionEndpoint for QueryDecision {
    fn model(&self) -> &str {
        "context-benchmark-query-agent"
    }

    fn evaluate(&self, state: &Value, questions: &Value) -> std::result::Result<Value, DecisionEndpointError> {
        let _exchange = self.0.lock().map_err(|_| DecisionEndpointError::InvalidResponse("decision lock"))?;
        send(&json!({"event":"decision", "state":state, "questions":questions}))
            .map_err(|err| DecisionEndpointError::Failure(err.to_string()))?;
        receive()
            .map_err(|err| DecisionEndpointError::Failure(err.to_string()))?
            .ok_or(DecisionEndpointError::InvalidResponse("decision input closed"))
    }
}

struct RetainOffer(Mutex<Vec<String>>);

impl DecisionEndpoint for RetainOffer {
    fn model(&self) -> &str { "local-freshness-ablation" }

    fn evaluate(&self, state: &Value, _: &Value) -> std::result::Result<Value, DecisionEndpointError> {
        if let Some(candidates) = state["candidates"].as_array() {
            let mut offers = self.0.lock().unwrap();
            offers.extend(candidates.iter().filter_map(|c| c["memory"]["memory_id"].as_str().map(str::to_owned)));
        }
        Ok(json!({"version":1,"approved":[]}))
    }
}

fn freshness_comparison(snapshot: &RelRetrievalSnapshot, query: &str, scope: &AgenticScope<'_>) -> Result<Value> {
    let mut without = snapshot.clone();
    for memory in &mut without.memories {
        memory.freshness = None;
    }
    let replay = |snapshot| -> Result<Vec<String>> {
        let recorder = RetainOffer(Mutex::new(Vec::new()));
        let action = RetrievalAction::Query(query.to_owned());
        evaluate_scoped_snapshot_retrieval(
            &recorder, &RetrievalTurn::default(), snapshot, action, None, None, &[], Some(scope),
        )?;
        Ok(recorder.0.into_inner().unwrap())
    };
    Ok(json!({"retained":replay(snapshot)?, "neutral":replay(&without)?}))
}

fn node_ref(node: NodeRef) -> Value {
    match node {
        NodeRef::Memory(id) => json!({"kind":"memory", "id":encode(&id)}),
        NodeRef::Entity(id) => json!({"kind":"entity", "id":encode(&id)}),
    }
}

fn graph_edge(edge: &Relation) -> Value {
    json!({
        "source": node_ref(edge.source), "target": node_ref(edge.target),
        "relation": format!("{:?}", edge.kind), "origin": format!("{:?}", edge.origin),
        "graph_version": edge.graph_version,
    })
}

fn memory(rel: &RelSession, id: MemoryId, revision: Option<u64>) -> Result<Value> {
    let read = rel.management_read();
    let (record, body) = read.memory_projection(id, revision)?;
    let freshness = rel.freshness_record_at(FreshnessMemoryId(id.0), rel.rel_turn_count())?;
    Ok(json!({
        "id": encode(&id.0), "revision": record.revision, "title": body.as_ref().map(|b| &b.title),
        "content": body.as_ref().map(|b| &b.content), "archived": record.archived,
        "superseded_by": record.superseded_by.map(|id| encode(&id.0)),
        "lifecycle": record.lifecycle_state, "temporal_status": record.temporal_status,
        "authority": record.authority_kind, "source_time_ns": record.source_time_ns,
        "source_conversation": record.content_source_conversation_id.as_ref()
            .or(record.grounding_source_conversation_id.as_ref()),
        "source_node": record.content_source_node_id.as_ref()
            .or(record.grounding_source_node_id.as_ref()).or(record.source_node_id.as_ref()),
        "freshness": freshness.map(|f| f.score), "freshness_admitted_at": freshness.and_then(|f| f.admitted_at_turn),
    }))
}

fn cases(rel: &RelSession) -> Value {
    let read = rel.management_read();
    let mut edges = Vec::new();
    let mut memories = BTreeMap::new();
    for edge in read.active_relations().filter(|edge| edge.kind == RelationKind::Supersedes) {
        edges.push(graph_edge(edge));
        for node in [edge.source, edge.target] {
            if let NodeRef::Memory(id) = node {
                memories.entry(encode(&id)).or_insert_with(|| memory(rel, MemoryId(id), None).ok());
            }
        }
    }
    json!({"edges":edges, "memories":memories})
}

fn execute(
    request: &Value,
    rel: &RelSession,
    snapshot: &RelRetrievalSnapshot,
    turn: &mut RetrievalTurn,
    decision: &QueryDecision,
) -> Result<Value> {
    let operation = request["op"].as_str().ok_or("missing op")?;
    let id = || memory_id(&request["id"]);
    let coordinate = |key: &'static str| request[key].as_str().ok_or(key);
    let identities = BTreeMap::new();
    let scope = AgenticScope {
        identities: &identities,
        ranking: RetrievalConfig { result_limit: 8, ..RetrievalConfig::default() },
    };
    match operation {
        "reset" => {
            *turn = RetrievalTurn::default();
            Ok(json!({"reset":true}))
        }
        "cases" => Ok(cases(rel)),
        "freshness_compare" => freshness_comparison(snapshot, coordinate("query")?, &scope),
        "memory" => memory(rel, id()?, request["revision"].as_u64()),
        "graph_neighbors" => {
            let anchor = id()?;
            let read = rel.management_read();
            if !read.memory_is_readable(anchor) { return Err("source Memory is unavailable".into()); }
            let mut relations = read.incident_relations(NodeRef::Memory(anchor.0)).collect::<Vec<_>>();
            relations.sort_by_key(|edge| (edge.kind != RelationKind::Supersedes, std::cmp::Reverse(edge.graph_version)));
            Ok(json!(relations.into_iter().take(12).map(|edge| {
                let other = if edge.source == NodeRef::Memory(anchor.0) { edge.target } else { edge.source };
                let mut row = graph_edge(edge);
                if let NodeRef::Memory(neighbor) = other {
                    row["neighbor"] = memory(rel, MemoryId(neighbor), None).unwrap_or(Value::Null);
                }
                row
            }).collect::<Vec<_>>()))
        }
        "read_source" => {
            let conversation = coordinate("conversation")?;
            let node = coordinate("node")?;
            let row = rel.management_source_turn(conversation, node, 250 * 1024, false)?
                .ok_or("Archive turn does not exist")?;
            Ok(json!({"conversation":conversation, "node":node, "parent":row.parent_node_id,
                "role":row.role, "time_ns":row.timestamp_ns, "content":row.content, "terminal":row.terminal}))
        }
        "read_echo" => Ok(json!(rel.echo_for_turn(coordinate("conversation")?, coordinate("node")?)?
            .iter().take(8).map(|event| json!({
                "sequence":event.sequence, "kind":format!("{:?}",event.kind), "name":event.name,
                "content":event.content,
            })).collect::<Vec<_>>())),
        "memory_query" | "refine_query" | "traverse_graph" => {
            let action = match operation {
                "memory_query" => RetrievalAction::Query(coordinate("query")?.to_owned()),
                "refine_query" => RetrievalAction::Refine(coordinate("query")?.to_owned()),
                _ => RetrievalAction::Traverse(vec![id()?]),
            };

            let evaluation = evaluate_scoped_snapshot_retrieval(
                decision, turn, snapshot, action, None, None, &[], Some(&scope),
            )?;
            *turn = evaluation.next;
            turn.confirm_selected(evaluation.memories.iter().map(|candidate| candidate.id))?;
            let results: Vec<_> = evaluation.memories.iter().filter_map(|candidate| {
                let mut entry = memory(rel, candidate.id, Some(candidate.revision)).ok()?;
                entry["rank_freshness"] = json!(candidate.freshness);
                if let Some(score) = evaluation.scores.get(&candidate.id) {
                    entry["lexical_score"] = json!(score.lexical);
                }
                Some(entry)
            }).collect();
            let anchors: Vec<_> = evaluation.anchors.iter().map(|anchor| json!({
                "anchor":encode(&anchor.anchor.0), "unseen":anchor.unseen_neighbors,
                "relations":anchor.relations.iter().filter(|r| anchor.approved.contains(&r.neighbor))
                    .map(|r| json!({"neighbor":encode(&r.neighbor.0), "kind":format!("{:?}",r.kind),
                        "direction":format!("{:?}",r.direction)})).collect::<Vec<_>>(),
            })).collect();
            Ok(json!({"results":results, "anchors":anchors}))
        }
        _ => Err("unknown benchmark operation".into()),
    }
}

fn main() -> Result<()> {
    let path = std::env::args_os().nth(1).ok_or("REL path required")?;
    let rel = RelSession::open_path_current(std::path::Path::new(&path))?;
    send(&json!({"event":"opened", "owner":encode(&rel.owner_id()), "archive_version":rel.archive_version()}))?;
    let snapshot = rel.retrieval_snapshot(None)?;
    let mut turn = RetrievalTurn::default();
    let decision = QueryDecision(Mutex::new(()));
    let scores = snapshot.memories.iter().filter_map(|m| m.freshness.map(|f| f.score)).collect::<BTreeSet<_>>();
    send(&json!({"event":"ready", "rel_turn":snapshot.rel_turn, "memory_version":snapshot.memory_version,
        "graph_version":snapshot.graph_version, "eligible_memories":snapshot.memories.len(),
        "retained_freshness":scores, "active_graph_edges":snapshot.active_relations.len()}))?;
    while let Some(input) = receive()? {
        let response = match execute(&input, &rel, &snapshot, &mut turn, &decision) {
            Ok(result) => json!({"event":"result", "result":result}),
            Err(err) => json!({"event":"error", "error":err.to_string()}),
        };
        send(&response)?;
    }
    Ok(())
}
