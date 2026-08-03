package benchmarkagent

import (
	"github.com/Lokee86/continuity-memory/internal/domain"
	"github.com/Lokee86/continuity-memory/internal/mcpserver"
)

const sourceNote = "Summaries and scores are navigational only; call memory_read for authoritative source turns before relying on details."

func overviewOutput(query string, candidates []domain.Candidate) mcpserver.OverviewOutput {
	memories := make([]mcpserver.OverviewItem, 0, len(candidates))
	for _, candidate := range candidates {
		summary, model := candidate.Fragment.Text, ""
		if candidate.Summary != nil && candidate.Summary.Text != "" {
			summary, model = candidate.Summary.Text, candidate.Summary.Model
		}
		score := candidate.CombinedScore
		if candidate.RerankScore != nil {
			score = *candidate.RerankScore
		}
		memories = append(memories, mcpserver.OverviewItem{
			FragmentHandle: candidate.Fragment.ID,
			ConversationID: candidate.Fragment.ConversationID,
			StartSequence:  candidate.Fragment.StartSequence,
			EndSequence:    candidate.Fragment.EndSequence,
			CreatedAt:      candidate.Fragment.CreatedAt,
			Summary:        summary,
			SummaryModel:   model,
			RetrievalScore: score,
		})
	}
	return mcpserver.OverviewOutput{Query: query, Memories: memories,
		Note: "Summaries are deterministic navigation aids. Use memory_read for exact source turns."}
}

func searchOutput(candidates []domain.Candidate) mcpserver.SearchOutput {
	results := make([]mcpserver.SearchResult, 0, len(candidates))
	for _, candidate := range candidates {
		result := mcpserver.SearchResult{
			FragmentHandle: candidate.Fragment.ID,
			ConversationID: candidate.Fragment.ConversationID,
			StartSequence:  candidate.Fragment.StartSequence,
			EndSequence:    candidate.Fragment.EndSequence,
			LexicalScore:   candidate.LexicalScore,
			SemanticScore:  candidate.SemanticScore,
			CombinedScore:  candidate.CombinedScore,
			RerankScore:    candidate.RerankScore,
			Decision:       string(candidate.Decision),
			DecisionReason: candidate.DecisionReason,
		}
		if candidate.Summary != nil {
			result.Summary = candidate.Summary.Text
			result.SummaryAvailable = true
		}
		results = append(results, result)
	}
	return mcpserver.SearchOutput{Results: results, SourceRequired: true, Note: sourceNote}
}
