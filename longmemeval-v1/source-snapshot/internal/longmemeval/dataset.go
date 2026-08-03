package longmemeval

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"strings"
)

// Instance is one isolated LongMemEval question and synthetic history.
type Instance struct {
	QuestionID         string          `json:"question_id"`
	QuestionType       string          `json:"question_type"`
	Question           string          `json:"question"`
	Answer             json.RawMessage `json:"answer"`
	QuestionDate       string          `json:"question_date"`
	HaystackSessionIDs []string        `json:"haystack_session_ids"`
	HaystackDates      []string        `json:"haystack_dates"`
	HaystackSessions   [][]Turn        `json:"haystack_sessions"`
	AnswerSessionIDs   []string        `json:"answer_session_ids"`
}

// Turn is the source dataset turn. HasAnswer is gold-only metadata and is never
// copied into a Continuity turn.
type Turn struct {
	Role      string `json:"role"`
	Content   string `json:"content"`
	HasAnswer bool   `json:"has_answer,omitempty"`
}

// Scan decodes the top-level JSON array one instance at a time. This avoids
// retaining the 277 MB short dataset or multi-gigabyte medium dataset in memory.
func Scan(reader io.Reader, visit func(Instance) error) error {
	if reader == nil {
		return fmt.Errorf("longmemeval: dataset reader is required")
	}
	if visit == nil {
		return fmt.Errorf("longmemeval: visitor is required")
	}
	decoder := json.NewDecoder(reader)
	token, err := decoder.Token()
	if err != nil {
		return fmt.Errorf("longmemeval: read dataset: %w", err)
	}
	if delimiter, ok := token.(json.Delim); !ok || delimiter != '[' {
		return fmt.Errorf("longmemeval: dataset must be a JSON array")
	}

	seen := make(map[string]struct{})
	for index := 0; decoder.More(); index++ {
		var instance Instance
		if err := decoder.Decode(&instance); err != nil {
			return fmt.Errorf("longmemeval: decode instance %d: %w", index, err)
		}
		if err := validateInstance(instance); err != nil {
			return fmt.Errorf("longmemeval: invalid instance %d: %w", index, err)
		}
		if _, exists := seen[instance.QuestionID]; exists {
			return fmt.Errorf("longmemeval: duplicate question_id %q", instance.QuestionID)
		}
		seen[instance.QuestionID] = struct{}{}
		if err := visit(instance); err != nil {
			return err
		}
	}
	if _, err := decoder.Token(); err != nil {
		return fmt.Errorf("longmemeval: close dataset array: %w", err)
	}
	if decoder.Decode(&struct{}{}) != io.EOF {
		return fmt.Errorf("longmemeval: unexpected content after dataset array")
	}
	return nil
}

// Find returns one instance without loading the complete dataset.
func Find(reader io.Reader, questionID string) (Instance, error) {
	questionID = strings.TrimSpace(questionID)
	if questionID == "" {
		return Instance{}, fmt.Errorf("longmemeval: question_id is required")
	}
	var found Instance
	errFound := fmt.Errorf("longmemeval: found")
	err := Scan(reader, func(instance Instance) error {
		if instance.QuestionID != questionID {
			return nil
		}
		found = instance
		return errFound
	})
	if err == errFound {
		return found, nil
	}
	if err != nil {
		return Instance{}, err
	}
	return Instance{}, fmt.Errorf("longmemeval: question_id %q not found", questionID)
}

func validateInstance(instance Instance) error {
	if strings.TrimSpace(instance.QuestionID) == "" {
		return fmt.Errorf("question_id is required")
	}
	if strings.TrimSpace(instance.QuestionType) == "" || strings.TrimSpace(instance.Question) == "" {
		return fmt.Errorf("question_type and question are required")
	}
	if len(bytes.TrimSpace(instance.Answer)) == 0 || bytes.Equal(bytes.TrimSpace(instance.Answer), []byte("null")) {
		return fmt.Errorf("answer is required")
	}
	if strings.TrimSpace(instance.QuestionDate) == "" {
		return fmt.Errorf("question_date is required")
	}
	count := len(instance.HaystackSessions)
	if len(instance.HaystackSessionIDs) != count || len(instance.HaystackDates) != count {
		return fmt.Errorf("session ids, dates, and contents must have equal lengths")
	}
	seenSessions := make(map[string]struct{}, count)
	for sessionIndex, session := range instance.HaystackSessions {
		id := strings.TrimSpace(instance.HaystackSessionIDs[sessionIndex])
		if id == "" || strings.TrimSpace(instance.HaystackDates[sessionIndex]) == "" {
			return fmt.Errorf("session %d requires an id and date", sessionIndex)
		}
		// The cleaned dataset can repeat the same source session as separate
		// dated haystack entries. Preserve each occurrence as its own opaque
		// Continuity conversation while retaining the shared source ID only in
		// private provenance.
		seenSessions[id] = struct{}{}
		for turnIndex, turn := range session {
			if turn.Role != "user" && turn.Role != "assistant" {
				return fmt.Errorf("session %d turn %d has unsupported role %q", sessionIndex, turnIndex, turn.Role)
			}
		}
	}
	for _, id := range instance.AnswerSessionIDs {
		if _, exists := seenSessions[id]; !exists {
			return fmt.Errorf("answer session id %q is not present in the history", id)
		}
	}
	return nil
}
