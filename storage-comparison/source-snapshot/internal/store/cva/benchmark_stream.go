package cva

import (
	"context"
	"fmt"

	"github.com/Lokee86/continuity-memory/internal/benchmarkdata"
)

const benchmarkStreamPageSize = 10_000

type BenchmarkStreamOptions struct {
	IncludeVectors bool
	IncludeHistory bool
	PageSize       int
}

// StreamBenchmark emits a consistent logical CVA view without materializing
// the complete archive in Go memory. The caller must ensure the CVA is not
// being mutated concurrently.
func (s *Store) StreamBenchmark(ctx context.Context, options BenchmarkStreamOptions, sink benchmarkdata.Sink) (benchmarkdata.StreamStats, error) {
	stats := benchmarkdata.StreamStats{ArchiveID: s.ArchiveID()}
	if sink == nil {
		return stats, fmt.Errorf("cva: benchmark sink is required")
	}
	if options.PageSize <= 0 {
		options.PageSize = benchmarkStreamPageSize
	}
	if err := ctx.Err(); err != nil {
		return stats, err
	}
	if err := sink.Archive(stats.ArchiveID); err != nil {
		return stats, err
	}
	if err := s.streamBenchmarkArchive(ctx, options.PageSize, sink, &stats); err != nil {
		return stats, err
	}
	if err := s.streamBenchmarkPrivate(ctx, options, sink, &stats); err != nil {
		return stats, err
	}
	if err := s.streamBenchmarkMemory(ctx, options, sink, &stats); err != nil {
		return stats, err
	}
	return stats, ctx.Err()
}
