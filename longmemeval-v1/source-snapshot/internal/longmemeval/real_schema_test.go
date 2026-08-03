package longmemeval

import (
	"strings"
	"testing"
)

func TestScanAllowsRepeatedSourceSessionOccurrences(t *testing.T) {
	dataset := `[
	  {
	    "question_id":"q",
	    "question_type":"single-session-user",
	    "question":"What happened?",
	    "answer":"x",
	    "question_date":"2023/05/30 (Tue) 23:40",
	    "haystack_session_ids":["same","same"],
	    "haystack_dates":["2023/05/20 (Sat) 02:21","2023/05/21 (Sun) 03:22"],
	    "haystack_sessions":[
	      [{"role":"user","content":"first"}],
	      [{"role":"user","content":"second","has_answer":true}]
	    ],
	    "answer_session_ids":["same"]
	  }
	]`
	var prepared PreparedInstance
	err := Scan(strings.NewReader(dataset), func(instance Instance) error {
		var err error
		prepared, err = Prepare(instance)
		return err
	})
	if err != nil {
		t.Fatal(err)
	}
	if len(prepared.Provenance) != 2 || prepared.Provenance[0].ConversationID == prepared.Provenance[1].ConversationID {
		t.Fatalf("duplicate source occurrences were not separated: %+v", prepared.Provenance)
	}
	if prepared.Provenance[0].SourceSessionID != "same" || prepared.Provenance[1].SourceSessionID != "same" {
		t.Fatalf("source provenance changed: %+v", prepared.Provenance)
	}
}
