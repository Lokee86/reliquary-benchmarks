package cva

import (
	"context"

	"github.com/Lokee86/continuity-memory/internal/benchmarkdata"
	"github.com/Lokee86/continuity-memory/internal/domain"
)

func (s *Store) streamBenchmarkMemory(ctx context.Context, options BenchmarkStreamOptions, sink benchmarkdata.Sink, stats *benchmarkdata.StreamStats) error {
	request := domain.WorkingMemoryListRequest{Limit: domain.MaxWorkingMemoryListLimit}
	for {
		page, err := s.ListWorkingMemories(ctx, request)
		if err != nil {
			return err
		}
		for _, value := range page.Memories {
			if err := sink.WorkingMemory(value); err != nil {
				return err
			}
			stats.WorkingMemories++
		}
		if page.NextCursor == "" {
			break
		}
		request.Cursor = page.NextCursor
	}
	if options.IncludeHistory {
		cursor := ""
		for {
			page, err := s.WorkingMemoryChanges(ctx, cursor, 500)
			if err != nil {
				return err
			}
			for _, change := range page.Changes {
				if err := sink.WorkingMemoryRevision(change.Memory); err != nil {
					return err
				}
				stats.WorkingMemoryRevisions++
			}
			if page.NextCursor == "" || len(page.Changes) == 0 {
				break
			}
			cursor = page.NextCursor
		}
	}

	graphPageSize := options.PageSize
	if graphPageSize > 500 {
		graphPageSize = 500
	}
	for offset := uint64(0); ; offset += uint64(graphPageSize) {
		edges, err := s.ListGraphEdges(ctx, offset, graphPageSize)
		if err != nil {
			return err
		}
		for _, edge := range edges {
			value := benchmarkGraphEdge(edge)
			if err := sink.GraphEdge(value); err != nil {
				return err
			}
			stats.GraphEdges++
			if options.IncludeHistory {
				revisions, err := s.GraphEdgeHistory(ctx, edge.ID)
				if err != nil {
					return err
				}
				for _, revision := range revisions {
					if err := sink.GraphEdgeRevision(benchmarkGraphEdge(revision)); err != nil {
						return err
					}
					stats.GraphEdgeRevisions++
				}
			}
		}
		if len(edges) < graphPageSize {
			break
		}
	}
	return nil
}
