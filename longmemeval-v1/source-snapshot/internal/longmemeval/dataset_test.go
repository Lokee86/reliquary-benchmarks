package longmemeval

import (
	"bytes"
	"encoding/json"
	"strings"
	"testing"
	"time"
)

const fixture = `[
  {
    "question_id": "q1_abs",
    "question_type": "single-session-user",
    "question": "What color was the bicycle?",
    "answer": "blue",
    "question_date": "2023/05/30 (Tue) 23:40",
    "haystack_session_ids": ["answer_secret", "sharegpt_other"],
    "haystack_dates": ["2023/05/20 (Sat) 02:21", "2023/05/21 (Sun) 03:22"],
    "haystack_sessions": [
      [{"role":"user","content":"My bicycle is blue.","has_answer":true}],
      [{"role":"assistant","content":"Unrelated filler."}]
    ],
    "answer_session_ids": ["answer_secret"]
  }
]`

func TestScanAndFind(t *testing.T) {
	count := 0
	if err := Scan(strings.NewReader(fixture), func(instance Instance) error {
		count++
		if instance.QuestionID != "q1_abs" || !instance.HaystackSessions[0][0].HasAnswer {
			t.Fatalf("unexpected instance: %+v", instance)
		}
		return nil
	}); err != nil {
		t.Fatal(err)
	}
	if count != 1 {
		t.Fatalf("count = %d", count)
	}
	instance, err := Find(strings.NewReader(fixture), "q1_abs")
	if err != nil || instance.Question != "What color was the bicycle?" {
		t.Fatalf("find: %+v, %v", instance, err)
	}
}

func TestPrepareStripsGoldAndOpaqueSourceIDs(t *testing.T) {
	instance, err := Find(strings.NewReader(fixture), "q1_abs")
	if err != nil {
		t.Fatal(err)
	}
	prepared, err := Prepare(instance)
	if err != nil {
		t.Fatal(err)
	}
	if len(prepared.Turns) != 2 || prepared.Turns[0].ConversationID != "session-000001" {
		t.Fatalf("unexpected turns: %+v", prepared.Turns)
	}
	expectedTime, _ := time.ParseInLocation(timestampLayout, "2023/05/20 (Sat) 02:21", time.UTC)
	if !prepared.Turns[0].CreatedAt.Equal(expectedTime) {
		t.Fatalf("created_at = %v", prepared.Turns[0].CreatedAt)
	}
	encoded, err := json.Marshal(prepared.Turns)
	if err != nil {
		t.Fatal(err)
	}
	for _, forbidden := range [][]byte{[]byte("answer_secret"), []byte("has_answer"), []byte("q1_abs")} {
		if bytes.Contains(encoded, forbidden) {
			t.Fatalf("reader-safe turns leaked %q: %s", forbidden, encoded)
		}
	}
	if prepared.Provenance[0].SourceSessionID != "answer_secret" {
		t.Fatalf("provenance lost source id: %+v", prepared.Provenance)
	}
	readerCase, err := json.Marshal(instance.ReaderCase())
	if err != nil {
		t.Fatal(err)
	}
	if bytes.Contains(readerCase, []byte("q1_abs")) || bytes.Contains(readerCase, []byte("answer_secret")) {
		t.Fatalf("reader case leaked benchmark labels: %s", readerCase)
	}
}

func TestScanRejectsMismatchedParallelArrays(t *testing.T) {
	bad := strings.Replace(fixture, `"haystack_dates": ["2023/05/20 (Sat) 02:21", "2023/05/21 (Sun) 03:22"]`, `"haystack_dates": ["2023/05/20 (Sat) 02:21"]`, 1)
	err := Scan(strings.NewReader(bad), func(Instance) error { return nil })
	if err == nil || !strings.Contains(err.Error(), "equal lengths") {
		t.Fatalf("unexpected error: %v", err)
	}
}
