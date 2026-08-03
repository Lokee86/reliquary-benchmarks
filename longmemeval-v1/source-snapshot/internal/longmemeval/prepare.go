package longmemeval

import (
	"encoding/json"
	"fmt"
	"time"

	"github.com/Lokee86/continuity-memory/internal/domain"
)

const timestampLayout = "2006/01/02 (Mon) 15:04"

// PreparedInstance separates reader-safe archive turns from private benchmark
// provenance. Provenance must never be imported into Continuity or shown to the
// reader because source session IDs can identify evidence sessions.
type PreparedInstance struct {
	Turns      []domain.Turn
	Provenance []SessionProvenance
}

type SessionProvenance struct {
	ConversationID  string `json:"conversation_id"`
	SourceSessionID string `json:"source_session_id"`
	SourceDate      string `json:"source_date"`
}

// ReaderCase is the only question payload intended for the agent runner.
type ReaderCase struct {
	Question     string `json:"question"`
	QuestionDate string `json:"question_date"`
}

func (instance Instance) ReaderCase() ReaderCase {
	return ReaderCase{Question: instance.Question, QuestionDate: instance.QuestionDate}
}

// GoldCase is written separately from the reader-safe turn stream.
type GoldCase struct {
	QuestionID       string          `json:"question_id"`
	QuestionType     string          `json:"question_type"`
	Question         string          `json:"question"`
	Answer           json.RawMessage `json:"answer"`
	QuestionDate     string          `json:"question_date"`
	AnswerSessionIDs []string        `json:"answer_session_ids"`
}

func (instance Instance) GoldCase() GoldCase {
	return GoldCase{
		QuestionID: instance.QuestionID, QuestionType: instance.QuestionType,
		Question: instance.Question, Answer: append(json.RawMessage(nil), instance.Answer...),
		QuestionDate:     instance.QuestionDate,
		AnswerSessionIDs: append([]string(nil), instance.AnswerSessionIDs...),
	}
}

// Prepare builds opaque reader-safe identifiers and strips all gold labels.
func Prepare(instance Instance) (PreparedInstance, error) {
	if err := validateInstance(instance); err != nil {
		return PreparedInstance{}, err
	}
	prepared := PreparedInstance{}
	for sessionIndex, session := range instance.HaystackSessions {
		createdAt, err := time.ParseInLocation(timestampLayout, instance.HaystackDates[sessionIndex], time.UTC)
		if err != nil {
			return PreparedInstance{}, fmt.Errorf("longmemeval: parse session %d date: %w", sessionIndex, err)
		}
		conversationID := fmt.Sprintf("session-%06d", sessionIndex+1)
		prepared.Provenance = append(prepared.Provenance, SessionProvenance{
			ConversationID:  conversationID,
			SourceSessionID: instance.HaystackSessionIDs[sessionIndex],
			SourceDate:      instance.HaystackDates[sessionIndex],
		})
		for turnIndex, source := range session {
			turn := domain.Turn{
				ID:             fmt.Sprintf("turn-%06d-%06d", sessionIndex+1, turnIndex+1),
				ConversationID: conversationID,
				Sequence:       int64(turnIndex),
				Role:           domain.Role(source.Role),
				Content:        source.Content,
				CreatedAt:      createdAt,
				Metadata: map[string]string{
					"source":              "longmemeval-v1",
					"source_session_date": instance.HaystackDates[sessionIndex],
				},
			}
			if err := domain.ValidateTurn(turn); err != nil {
				return PreparedInstance{}, fmt.Errorf("longmemeval: session %d turn %d: %w", sessionIndex, turnIndex, err)
			}
			prepared.Turns = append(prepared.Turns, turn)
		}
	}
	return prepared, nil
}
