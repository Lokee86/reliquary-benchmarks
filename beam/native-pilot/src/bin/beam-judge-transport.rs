use anyhow::{Context, Result, bail};
use reliquary_switchboard::{
    ConfigFile, CredentialId, GeneralEndpointError, GeneralModelEndpoint, GeneralRoute,
    ModelProvider, ModelRoute, ModelSlot,
};
use serde::Deserialize;
use serde_json::json;
use std::{
    io::{self, BufRead, BufWriter, Write},
    path::PathBuf,
};

const MODEL: &str = "gpt-5.6-luna";

#[derive(Deserialize)]
struct Request {
    system: String,
    prompt: String,
    #[serde(default)]
    track_usage: bool,
}

fn main() -> Result<()> {
    let mut args = std::env::args_os().skip(1);
    let path = PathBuf::from(args.next().context("Expected a Reliquary config path")?);
    let credential = args.next().context("Expected a Codex credential ID")?;
    if args.next().is_some() {
        bail!("Expected only a Reliquary config path and a Codex credential ID");
    }
    let mut profile = ConfigFile::open(&path)?;
    profile.set_model(
        ModelSlot::General,
        &ModelRoute::General(GeneralRoute {
            endpoint: GeneralModelEndpoint {
                provider: ModelProvider::OpenAiCodex,
                model: MODEL.into(),
                url: String::new(),
                credential_id: CredentialId::new(credential.to_string_lossy().into_owned())?,
            },
            reasoning_effort: Some("low"),
        }),
    )?;
    let endpoint = profile
        .bind_without_completion_limits()?
        .general_endpoint()
        .context("Judge route was unavailable")?;
    let mut stdout = BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let request: Request = serde_json::from_str(&line?)?;
        let system = if request.system.is_empty() {
            "You are a helpful assistant."
        } else {
            &request.system
        };
        let mut usage = Vec::new();
        let result = if request.track_usage {
            endpoint.complete_text_with_usage(system, &request.prompt, &mut |receipt| {
                usage.push(receipt);
                Ok(())
            })
        } else {
            endpoint.complete_text(system, &request.prompt)
        };
        let mut reply = match result {
            Ok(content) => json!({"content": content, "model": MODEL}),
            Err(error) => {
                let (status, retry_after_ms) = match &error {
                    GeneralEndpointError::Backpressure { retry_after, .. } => {
                        (Some(429), retry_after.map(|duration| duration.as_millis()))
                    }
                    GeneralEndpointError::HttpStatus(status) => (Some(*status), None),
                    _ => (None, None),
                };
                json!({"error": error.to_string(), "status": status, "retry_after_ms": retry_after_ms})
            }
        };
        if request.track_usage {
            reply["usage"] = json!(usage);
        }
        serde_json::to_writer(&mut stdout, &reply)?;
        stdout.write_all(b"\n")?;
        stdout.flush()?;
    }
    Ok(())
}
