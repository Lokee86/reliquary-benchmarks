package cva

import (
	"context"
	"fmt"
	"sort"
	"time"

	"github.com/Lokee86/continuity-memory/bindings/go/continuity"
	"github.com/Lokee86/continuity-memory/internal/benchmarkdata"
	"github.com/Lokee86/continuity-memory/internal/domain"
)

func (s *Store) streamBenchmarkArchive(ctx context.Context, pageSize int, sink benchmarkdata.Sink, stats *benchmarkdata.StreamStats) error {
	config := nativeArchiveConfig()
	var conversationOffset uint64
	for {
		page, err := s.container.ArchiveConversationList(config, conversationOffset, pageSize)
		if err != nil {
			return err
		}
		for _, item := range page.Items {
			if err := sink.Conversation(archiveConversationSummary(item)); err != nil {
				return err
			}
			stats.Conversations++
		}
		if !page.More {
			break
		}
		conversationOffset = page.NextOffset
	}

	retrievals, err := s.benchmarkRetrievalsByConversation(ctx, pageSize)
	if err != nil {
		return err
	}
	if err := s.streamBenchmarkTurnsAndFragments(ctx, config, pageSize, retrievals, sink, stats); err != nil {
		return err
	}
	if err := s.streamBenchmarkFragmentJobs(ctx, sink); err != nil {
		return err
	}
	return s.streamBenchmarkSummaries(ctx, config, pageSize, sink, stats)
}

func (s *Store) benchmarkRetrievalsByConversation(ctx context.Context, pageSize int) (map[string][]continuity.ArchiveRetrieval, error) {
	result := make(map[string][]continuity.ArchiveRetrieval)
	var offset uint64
	for {
		if err := ctx.Err(); err != nil {
			return nil, err
		}
		page, err := s.container.ArchiveRetrievalList(nativeArchiveConfig(), offset, pageSize)
		if err != nil {
			return nil, err
		}
		for _, item := range page.Items {
			result[item.ConversationID] = append(result[item.ConversationID], item)
		}
		if !page.More {
			break
		}
		offset = page.NextOffset
	}
	for conversationID := range result {
		sort.Slice(result[conversationID], func(i, j int) bool {
			left, right := result[conversationID][i], result[conversationID][j]
			if left.FirstSequence != right.FirstSequence {
				return left.FirstSequence < right.FirstSequence
			}
			if left.LastSequence != right.LastSequence {
				return left.LastSequence < right.LastSequence
			}
			return left.ID < right.ID
		})
	}
	return result, nil
}

func (s *Store) streamBenchmarkFragmentJobs(ctx context.Context, sink benchmarkdata.Sink) error {
	s.mu.RLock()
	items := make([]benchmarkdata.FragmentJob, 0)
	for fragmentID, jobs := range s.jobs {
		for job, record := range jobs {
			items = append(items, benchmarkdata.FragmentJob{
				FragmentID: fragmentID, Job: job, State: record.State,
				Reason: record.Reason, StartedAt: record.StartedAt.UnixNano(),
			})
		}
	}
	s.mu.RUnlock()
	sort.Slice(items, func(i, j int) bool {
		if items[i].FragmentID != items[j].FragmentID {
			return items[i].FragmentID < items[j].FragmentID
		}
		return items[i].Job < items[j].Job
	})
	for _, item := range items {
		if err := ctx.Err(); err != nil {
			return err
		}
		if err := sink.FragmentJob(item); err != nil {
			return err
		}
	}
	return nil
}

func (s *Store) streamBenchmarkSummaries(ctx context.Context, config continuity.ArchiveConfig, pageSize int, sink benchmarkdata.Sink, stats *benchmarkdata.StreamStats) error {
	var offset uint64
	for {
		if err := ctx.Err(); err != nil {
			return err
		}
		page, err := s.container.ArchiveSummaryReadAll(config, offset, pageSize)
		if err != nil {
			return err
		}
		for _, item := range page.Items {
			record := item.Summary
			if record.Tombstone || record.SourceRetrievalUnit == nil {
				continue
			}
			version := 0
			_, _ = fmt.Sscan(record.ProducerVersion, &version)
			value := domain.Summary{
				ID: record.ID, FragmentID: *record.SourceRetrievalUnit,
				Text: string(item.Body), Model: record.ModelVersion,
				Version: version, CreatedAt: time.Unix(0, record.CreatedAt).UTC(),
			}
			if err := sink.Summary(value); err != nil {
				return err
			}
			stats.Summaries++
		}
		if !page.More {
			return nil
		}
		offset = page.NextOffset
	}
}
