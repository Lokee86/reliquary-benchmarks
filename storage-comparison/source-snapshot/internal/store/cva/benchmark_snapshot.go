package cva

import (
	"context"
	"fmt"
	"sort"
	"time"

	"github.com/Lokee86/continuity-memory/internal/benchmarkdata"
	"github.com/Lokee86/continuity-memory/internal/domain"
)

// BenchmarkSnapshot returns a consistent logical view for offline storage
// comparison. Callers should open a CVA that is not being mutated elsewhere.
func (s *Store) BenchmarkSnapshot(ctx context.Context, includeVectors, includeHistory bool) (benchmarkdata.Snapshot, error) {
	if err := s.checkContext(ctx); err != nil {
		return benchmarkdata.Snapshot{}, err
	}
	out := benchmarkdata.Snapshot{ArchiveID: s.ArchiveID()}
	var err error
	if out.Conversations, err = s.benchmarkConversations(ctx); err != nil {
		return out, err
	}
	if out.Turns, err = s.source.AllTurns(ctx); err != nil {
		return out, err
	}
	if out.Fragments, err = s.source.Fragments(ctx); err != nil {
		return out, err
	}
	if out.Summaries, err = s.benchmarkSummaries(); err != nil {
		return out, err
	}
	if out.WorkingMemories, err = s.benchmarkWorkingMemories(ctx); err != nil {
		return out, err
	}
	if includeHistory {
		if out.WorkingMemoryHistory, err = s.benchmarkWorkingMemoryHistory(ctx); err != nil {
			return out, err
		}
	}
	if out.GraphEdges, out.GraphEdgeHistory, err = s.benchmarkGraphEdges(ctx, includeHistory); err != nil {
		return out, err
	}
	if err = s.benchmarkPrivateState(&out, includeVectors); err != nil {
		return out, err
	}
	return out, nil
}

func (s *Store) benchmarkConversations(ctx context.Context) ([]domain.ConversationSummary, error) {
	var out []domain.ConversationSummary
	request := domain.ConversationListRequest{Limit: domain.MaxConversationListLimit, IncludeArchived: true, IncludeDeleted: true}
	for {
		page, err := s.ListConversations(ctx, request)
		if err != nil {
			return nil, err
		}
		out = append(out, page.Conversations...)
		if page.NextCursor == "" {
			return out, nil
		}
		request.Cursor = page.NextCursor
	}
}

func (s *Store) benchmarkWorkingMemories(ctx context.Context) ([]domain.WorkingMemory, error) {
	var out []domain.WorkingMemory
	request := domain.WorkingMemoryListRequest{Limit: domain.MaxWorkingMemoryListLimit}
	for {
		page, err := s.ListWorkingMemories(ctx, request)
		if err != nil {
			return nil, err
		}
		out = append(out, page.Memories...)
		if page.NextCursor == "" {
			return out, nil
		}
		request.Cursor = page.NextCursor
	}
}

func (s *Store) benchmarkSummaries() ([]domain.Summary, error) {
	var out []domain.Summary
	var offset uint64
	for {
		page, err := s.container.ArchiveSummaryList(nativeArchiveConfig(), offset, 500)
		if err != nil {
			return nil, err
		}
		for _, record := range page.Items {
			if record.Tombstone || record.SourceRetrievalUnit == nil {
				continue
			}
			body, found, err := s.container.ArchiveSummaryBody(nativeArchiveConfig(), record.ID)
			if err != nil {
				return nil, err
			}
			if !found {
				return nil, fmt.Errorf("cva: benchmark summary body %q is missing", record.ID)
			}
			version := 0
			_, _ = fmt.Sscan(record.ProducerVersion, &version)
			out = append(out, domain.Summary{ID: record.ID, FragmentID: *record.SourceRetrievalUnit, Text: string(body), Model: record.ModelVersion, Version: version, CreatedAt: time.Unix(0, record.CreatedAt).UTC()})
		}
		if !page.More {
			break
		}
		offset = page.NextOffset
	}
	sort.Slice(out, func(i, j int) bool { return out[i].ID < out[j].ID })
	return out, nil
}

func (s *Store) benchmarkWorkingMemoryHistory(ctx context.Context) ([]domain.WorkingMemory, error) {
	var out []domain.WorkingMemory
	cursor := ""
	for {
		page, err := s.WorkingMemoryChanges(ctx, cursor, 500)
		if err != nil {
			return nil, err
		}
		for _, change := range page.Changes {
			out = append(out, change.Memory)
		}
		if page.NextCursor == "" || len(page.Changes) == 0 {
			return out, nil
		}
		cursor = page.NextCursor
	}
}

func (s *Store) benchmarkGraphEdges(ctx context.Context, includeHistory bool) ([]benchmarkdata.GraphEdge, []benchmarkdata.GraphEdge, error) {
	var current, history []benchmarkdata.GraphEdge
	for offset := uint64(0); ; offset += 500 {
		edges, err := s.ListGraphEdges(ctx, offset, 500)
		if err != nil {
			return nil, nil, err
		}
		for _, edge := range edges {
			current = append(current, benchmarkGraphEdge(edge))
			if includeHistory {
				revisions, historyErr := s.GraphEdgeHistory(ctx, edge.ID)
				if historyErr != nil {
					return nil, nil, historyErr
				}
				for _, revision := range revisions {
					history = append(history, benchmarkGraphEdge(revision))
				}
			}
		}
		if len(edges) < 500 {
			break
		}
	}
	return current, history, nil
}

func (s *Store) benchmarkPrivateState(out *benchmarkdata.Snapshot, includeVectors bool) error {
	s.mu.RLock()
	profile := s.embeddingProfile
	generations := make([]domain.EmbeddingGeneration, 0, len(s.embeddingGenerations))
	for _, generation := range s.embeddingGenerations {
		generations = append(generations, generation)
	}
	embeddings := make([]embeddingRecord, 0, len(s.embeddings))
	for _, record := range s.embeddings {
		embeddings = append(embeddings, record)
	}
	imports := make([]domain.SourceImport, 0, len(s.sourceImports))
	for _, source := range s.sourceImports {
		imports = append(imports, source)
	}
	manifests := make([]sourceManifestRef, 0, len(s.sourceBodies))
	for key, sequence := range s.sourceBodies {
		manifests = append(manifests, sourceManifestRef{key: key, sequence: sequence})
	}
	for fragmentID, jobs := range s.jobs {
		for job, record := range jobs {
			out.FragmentJobs = append(out.FragmentJobs, benchmarkdata.FragmentJob{FragmentID: fragmentID, Job: job, State: record.State, Reason: record.Reason, StartedAt: record.StartedAt.UnixNano()})
		}
	}
	for _, episode := range s.episodes {
		out.Episodes = append(out.Episodes, episode)
	}
	for _, passes := range s.episodeProcessing {
		out.EpisodeProcessing = append(out.EpisodeProcessing, passes...)
	}
	for _, episode := range s.insomniaEpisodes {
		out.InsomniaEpisodes = append(out.InsomniaEpisodes, episode)
	}
	s.mu.RUnlock()

	if profile != nil {
		copy := cloneEmbeddingProfile(*profile)
		out.EmbeddingProfile = &copy
	}
	out.EmbeddingGenerations = generations
	out.SourceImports = imports
	if includeVectors {
		for _, record := range embeddings {
			payload, err := s.readBody(record.BodySequence)
			if err != nil {
				return err
			}
			out.Embeddings = append(out.Embeddings, benchmarkdata.Embedding{
				FragmentID: record.FragmentID, GenerationID: record.GenerationID,
				Model: record.Model, Dimensions: record.Dimensions,
				Encoding: normalizeVectorEncoding(record.Encoding), CreatedAt: record.CreatedAt.UnixNano(),
				Payload: append([]byte(nil), payload...),
			})
		}
	}
	for _, ref := range manifests {
		body, err := s.readBody(ref.sequence)
		if err != nil {
			return err
		}
		conversations, nodes, assets, err := decodeBenchmarkSourceBody(ref.key, body)
		if err != nil {
			return err
		}
		out.SourceConversations = append(out.SourceConversations, conversations...)
		out.SourceNodes = append(out.SourceNodes, nodes...)
		out.SourceAssets = append(out.SourceAssets, assets...)
	}
	benchmarkSortSnapshot(out)
	return nil
}

func benchmarkGraphEdge(edge domain.GraphEdge) benchmarkdata.GraphEdge {
	return benchmarkdata.GraphEdge{
		EdgeID: edge.ID, Source: edge.SourceID, Target: edge.TargetID,
		Relation: string(edge.Relationship), Lane: string(edge.Lane), Revision: edge.Revision,
		MutationID: edge.MutationID, Confidence: edge.ConfidenceBasis, Provenance: edge.Provenance,
		Pinned: edge.Pinned, ProducerVersion: edge.ProducerVersion, Active: edge.Active,
		Timestamp: uint64(edge.CreatedAt.UnixNano()),
	}
}

func benchmarkSortSnapshot(out *benchmarkdata.Snapshot) {
	sort.Slice(out.FragmentJobs, func(i, j int) bool {
		return out.FragmentJobs[i].FragmentID+out.FragmentJobs[i].Job < out.FragmentJobs[j].FragmentID+out.FragmentJobs[j].Job
	})
	sort.Slice(out.EmbeddingGenerations, func(i, j int) bool { return out.EmbeddingGenerations[i].ID < out.EmbeddingGenerations[j].ID })
	sort.Slice(out.Embeddings, func(i, j int) bool { return out.Embeddings[i].FragmentID < out.Embeddings[j].FragmentID })
	sort.Slice(out.WorkingMemoryHistory, func(i, j int) bool {
		if out.WorkingMemoryHistory[i].ID != out.WorkingMemoryHistory[j].ID {
			return out.WorkingMemoryHistory[i].ID < out.WorkingMemoryHistory[j].ID
		}
		return out.WorkingMemoryHistory[i].Revision < out.WorkingMemoryHistory[j].Revision
	})
	sort.Slice(out.GraphEdges, func(i, j int) bool { return out.GraphEdges[i].EdgeID < out.GraphEdges[j].EdgeID })
	sort.Slice(out.GraphEdgeHistory, func(i, j int) bool {
		if out.GraphEdgeHistory[i].EdgeID != out.GraphEdgeHistory[j].EdgeID {
			return out.GraphEdgeHistory[i].EdgeID < out.GraphEdgeHistory[j].EdgeID
		}
		return out.GraphEdgeHistory[i].Revision < out.GraphEdgeHistory[j].Revision
	})
	sort.Slice(out.SourceImports, func(i, j int) bool { return out.SourceImports[i].ID < out.SourceImports[j].ID })
	sort.Slice(out.SourceConversations, func(i, j int) bool { return out.SourceConversations[i].BranchID < out.SourceConversations[j].BranchID })
	sort.Slice(out.Episodes, func(i, j int) bool { return out.Episodes[i].Sequence < out.Episodes[j].Sequence })
	sort.Slice(out.EpisodeProcessing, func(i, j int) bool { return out.EpisodeProcessing[i].ID < out.EpisodeProcessing[j].ID })
	sort.Slice(out.InsomniaEpisodes, func(i, j int) bool { return out.InsomniaEpisodes[i].ID < out.InsomniaEpisodes[j].ID })
}
