mod bridge;
mod context_ops;
mod protocol;
mod views;

use bridge::Bridge;
use protocol::Envelope;
use serde_json::{Value, json};
use std::io::{self, BufRead, Write};

fn main() {
    let stdin = io::stdin();
    let mut stdout = io::BufWriter::new(io::stdout().lock());
    let mut bridge = Bridge::default();

    for line in stdin.lock().lines() {
        let line = match line {
            Ok(line) if !line.trim().is_empty() => line,
            Ok(_) => continue,
            Err(error) => {
                write_response(&mut stdout, None, Err(error.to_string()));
                break;
            }
        };
        let envelope = match serde_json::from_str::<Envelope>(&line) {
            Ok(value) => value,
            Err(error) => {
                write_response(&mut stdout, None, Err(format!("invalid request: {error}")));
                continue;
            }
        };
        let id = envelope.id;
        let shutdown = matches!(envelope.command, protocol::Command::Shutdown);
        let result = bridge.execute(envelope.command);
        write_response(&mut stdout, id, result);
        if shutdown {
            break;
        }
    }
}

fn write_response(out: &mut impl Write, id: Option<u64>, result: Result<Value, String>) {
    let value = match result {
        Ok(result) => json!({"id": id, "ok": true, "result": result}),
        Err(error) => json!({"id": id, "ok": false, "error": error}),
    };
    let _ = writeln!(out, "{}", value);
    let _ = out.flush();
}
