package main

import (
	"os"
	"path/filepath"
	"testing"
)

func TestAuditPreparedRejectsReaderSchemaLeak(t *testing.T) {
	root := t.TempDir()
	dataset := filepath.Join(root, "dataset.json")
	output := filepath.Join(root, "prepared")
	if err := os.WriteFile(dataset, []byte(phase2Fixture), 0o600); err != nil {
		t.Fatal(err)
	}
	if _, err := prepareDataset(dataset, "revision-1", output, 1); err != nil {
		t.Fatal(err)
	}
	question := filepath.Join(output, "reader", "000001", "question.json")
	if err := os.WriteFile(question, []byte(`{"question":"What color was the bicycle?","question_date":"2023/05/30 (Tue) 23:40","question_id":"q1_abs"}`), 0o600); err != nil {
		t.Fatal(err)
	}
	if _, err := auditPreparedRoot(output); err == nil {
		t.Fatal("expected reader schema leak to fail audit")
	}
}

func TestAuditPreparedRejectsUnexpectedReaderFile(t *testing.T) {
	root := t.TempDir()
	dataset := filepath.Join(root, "dataset.json")
	output := filepath.Join(root, "prepared")
	if err := os.WriteFile(dataset, []byte(phase2Fixture), 0o600); err != nil {
		t.Fatal(err)
	}
	if _, err := prepareDataset(dataset, "revision-1", output, 1); err != nil {
		t.Fatal(err)
	}
	extra := filepath.Join(output, "reader", "000001", "labels.json")
	if err := os.WriteFile(extra, []byte(`{"has_answer":true}`), 0o600); err != nil {
		t.Fatal(err)
	}
	if _, err := auditPreparedRoot(output); err == nil {
		t.Fatal("expected unexpected reader file to fail audit")
	}
}
