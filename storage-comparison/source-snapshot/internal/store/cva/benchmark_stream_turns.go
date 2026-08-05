package cva

import (
	"context"
	"fmt"
	"time"

	"github.com/Lokee86/continuity-memory/bindings/go/continuity"
	"github.com/Lokee86/continuity-memory/internal/benchmarkdata"
	"github.com/Lokee86/continuity-memory/internal/domain"
	"github.com/Lokee86/continuity-memory/internal/turningest"
)

func (s *Store) streamBenchmarkTurnsAndFragments(ctx context.Context, config continuity.ArchiveConfig, pageSize int, retrievals map[string][]continuity.ArchiveRetrieval, sink benchmarkdata.Sink, stats *benchmarkdata.StreamStats) error {
	var offset uint64
	currentConversation := ""
	currentTurns := make([]domain.Turn, 0)
	flush := func() error {
		if currentConversation == "" {
			return nil
		}
		for _, retrieval := range retrievals[currentConversation] {
			selected := selectBenchmarkTurns(currentTurns, retrieval.FirstSequence, retrieval.LastSequence)
			if len(selected) == 0 {
				return fmt.Errorf("cva: benchmark fragment %q has no turns", retrieval.ID)
			}
			text := turningest.FormatTurns(selected)
			if len(selected) == 1 && selected[0].Metadata["continuity.synthetic_fragment"] == "1" {
				text = selected[0].Content
			}
			fragment := domain.Fragment{
				ID: retrieval.ID, ConversationID: retrieval.ConversationID,
				StartSequence: int64(retrieval.FirstSequence), EndSequence: int64(retrieval.LastSequence),
				Text: text, CreatedAt: selected[len(selected)-1].CreatedAt,
			}
			if err := sink.Fragment(fragment); err != nil {
				return err
			}
			stats.Fragments++
		}
		currentTurns = currentTurns[:0]
		return nil
	}

	for {
		if err := ctx.Err(); err != nil {
			return err
		}
		page, err := s.container.ArchiveTurnReadAll(config, offset, pageSize)
		if err != nil {
			return err
		}
		for _, item := range page.Items {
			turn := benchmarkArchiveTurn(item)
			if currentConversation != "" && turn.ConversationID != currentConversation {
				if err := flush(); err != nil {
					return err
				}
			}
			currentConversation = turn.ConversationID
			if err := sink.Turn(turn); err != nil {
				return err
			}
			stats.Turns++
			currentTurns = append(currentTurns, turn)
		}
		if !page.More {
			break
		}
		offset = page.NextOffset
	}
	return flush()
}

func benchmarkArchiveTurn(item continuity.ArchiveTurnRead) domain.Turn {
	metadata := make(map[string]string, len(item.Turn.Metadata))
	for key, value := range item.Turn.Metadata {
		metadata[key] = value
	}
	if len(metadata) == 0 {
		metadata = nil
	}
	return domain.Turn{
		ID: item.Turn.ID, ConversationID: item.Turn.ConversationID,
		Sequence: int64(item.Turn.Sequence), Role: domain.Role(item.Turn.Role),
		Content: string(item.Body), CreatedAt: time.Unix(0, item.Turn.Timestamp).UTC(),
		Metadata: metadata,
	}
}

func selectBenchmarkTurns(turns []domain.Turn, first, last uint64) []domain.Turn {
	selected := make([]domain.Turn, 0, int(last-first+1))
	for _, turn := range turns {
		sequence := uint64(turn.Sequence)
		if sequence >= first && sequence <= last {
			selected = append(selected, turn)
		}
	}
	return selected
}
