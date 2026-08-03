package main

import "testing"

func TestSelectAgentCasesSupportsOrdinalAndQuestionID(t *testing.T) {
	cases := []caseManifest{{Ordinal: 1, QuestionID: "q-one"}, {Ordinal: 2, QuestionID: "q-two"}}
	selected, err := selectAgentCases(cases, "000002", 0)
	if err != nil || len(selected) != 1 || selected[0].QuestionID != "q-two" {
		t.Fatalf("ordinal selection failed: selected=%v err=%v", selected, err)
	}
	selected, err = selectAgentCases(cases, "q-one", 0)
	if err != nil || len(selected) != 1 || selected[0].Ordinal != 1 {
		t.Fatalf("question selection failed: selected=%v err=%v", selected, err)
	}
	selected, err = selectAgentCases(cases, "", 1)
	if err != nil || len(selected) != 1 || selected[0].Ordinal != 1 {
		t.Fatalf("limit selection failed: selected=%v err=%v", selected, err)
	}
}
