package longmemeval

import (
	"fmt"
	"strings"
)

// AuditPrepared verifies the reader-facing representation has no structural
// path back to benchmark labels or source session identifiers. Historical text
// is intentionally not inspected because evidence may contain answer strings.
func AuditPrepared(instance Instance, prepared PreparedInstance) error {
	if len(prepared.Provenance) != len(instance.HaystackSessions) {
		return fmt.Errorf("longmemeval: provenance count does not match session count")
	}
	expectedTurns := 0
	for _, session := range instance.HaystackSessions {
		expectedTurns += len(session)
	}
	if len(prepared.Turns) != expectedTurns {
		return fmt.Errorf("longmemeval: prepared turn count %d does not match source count %d", len(prepared.Turns), expectedTurns)
	}

	sourceIDs := make(map[string]struct{}, len(instance.HaystackSessionIDs))
	for _, id := range instance.HaystackSessionIDs {
		sourceIDs[id] = struct{}{}
	}
	for index, turn := range prepared.Turns {
		if !strings.HasPrefix(turn.ID, "turn-") || !strings.HasPrefix(turn.ConversationID, "session-") {
			return fmt.Errorf("longmemeval: reader turn %d does not use opaque identifiers", index)
		}
		if _, leaked := sourceIDs[turn.ID]; leaked {
			return fmt.Errorf("longmemeval: reader turn %d leaks a source session id", index)
		}
		if _, leaked := sourceIDs[turn.ConversationID]; leaked {
			return fmt.Errorf("longmemeval: reader turn %d leaks a source session id", index)
		}
		for key, value := range turn.Metadata {
			if key != "source" && key != "source_session_date" {
				return fmt.Errorf("longmemeval: reader turn %d has unexpected metadata key %q", index, key)
			}
			if _, leaked := sourceIDs[value]; leaked {
				return fmt.Errorf("longmemeval: reader turn %d metadata leaks a source session id", index)
			}
		}
	}
	return nil
}
