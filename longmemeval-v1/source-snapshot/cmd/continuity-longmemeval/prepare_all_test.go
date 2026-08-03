package main

import (
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

const phase2Fixture = `[
  {
    "question_id": "q1_abs",
    "question_type": "single-session-user",
    "question": "What color was the bicycle?",
    "answer": "blue",
    "question_date": "2023/05/30 (Tue) 23:40",
    "haystack_session_ids": ["answer_secret"],
    "haystack_dates": ["2023/05/20 (Sat) 02:21"],
    "haystack_sessions": [[
      {"role":"user","content":"My bicycle is blue.","has_answer":true},
      {"role":"assistant","content":"Noted."}
    ]],
    "answer_session_ids": ["answer_secret"]
  }
]`

func TestPrepareDatasetWritesSeparatedAuditedCorpus(t *testing.T) {
	root := t.TempDir()
	dataset := filepath.Join(root, "dataset.json")
	output := filepath.Join(root, "prepared")
	if err := os.WriteFile(dataset, []byte(phase2Fixture), 0o600); err != nil {
		t.Fatal(err)
	}
	manifest, err := prepareDataset(dataset, "revision-1", output, 1)
	if err != nil {
		t.Fatal(err)
	}
	if manifest.Instances != 1 || manifest.Sessions != 1 || manifest.Turns != 2 {
		t.Fatalf("unexpected manifest: %+v", manifest)
	}
	readerBytes, err := os.ReadFile(filepath.Join(output, "reader", "000001", "turns.jsonl"))
	if err != nil {
		t.Fatal(err)
	}
	for _, forbidden := range []string{"answer_secret", "has_answer", "q1_abs"} {
		if strings.Contains(string(readerBytes), forbidden) {
			t.Fatalf("reader output leaked %q: %s", forbidden, readerBytes)
		}
	}
	privateBytes, err := os.ReadFile(filepath.Join(output, "private", "000001", "case.json"))
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(string(privateBytes), "answer_secret") {
		t.Fatalf("private output lost evidence id: %s", privateBytes)
	}
	manifestBytes, err := os.ReadFile(filepath.Join(output, "private", "manifest.json"))
	if err != nil {
		t.Fatal(err)
	}
	var persisted datasetManifest
	if err := json.Unmarshal(manifestBytes, &persisted); err != nil {
		t.Fatal(err)
	}
	if persisted.DatasetRevision != "revision-1" || persisted.DatasetSHA256 == "" {
		t.Fatalf("persisted manifest incomplete: %+v", persisted)
	}
}

func TestPrepareDatasetRejectsWrongInstanceCount(t *testing.T) {
	root := t.TempDir()
	dataset := filepath.Join(root, "dataset.json")
	output := filepath.Join(root, "prepared")
	if err := os.WriteFile(dataset, []byte(phase2Fixture), 0o600); err != nil {
		t.Fatal(err)
	}
	if _, err := prepareDataset(dataset, "revision-1", output, 500); err == nil {
		t.Fatal("expected instance count error")
	}
	if _, err := os.Stat(output); !os.IsNotExist(err) {
		t.Fatalf("failed preparation published output: %v", err)
	}
}
