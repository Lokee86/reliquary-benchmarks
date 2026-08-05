package benchmarkdata

import "context"

// EmitSnapshot retains the old in-memory fixture path while sharing the same
// row-oriented sink used by the streaming CVA benchmark.
func EmitSnapshot(ctx context.Context, snapshot Snapshot, sink Sink) error {
	if err := sink.Archive(snapshot.ArchiveID); err != nil {
		return err
	}
	for _, value := range snapshot.Conversations {
		if err := ctx.Err(); err != nil {
			return err
		}
		if err := sink.Conversation(value); err != nil {
			return err
		}
	}
	for _, value := range snapshot.Turns {
		if err := sink.Turn(value); err != nil {
			return err
		}
	}
	for _, value := range snapshot.Fragments {
		if err := sink.Fragment(value); err != nil {
			return err
		}
	}
	for _, value := range snapshot.FragmentJobs {
		if err := sink.FragmentJob(value); err != nil {
			return err
		}
	}
	for _, value := range snapshot.Summaries {
		if err := sink.Summary(value); err != nil {
			return err
		}
	}
	if snapshot.EmbeddingProfile != nil {
		if err := sink.EmbeddingProfile(*snapshot.EmbeddingProfile); err != nil {
			return err
		}
	}
	for _, value := range snapshot.EmbeddingGenerations {
		if err := sink.EmbeddingGeneration(value); err != nil {
			return err
		}
	}
	for _, value := range snapshot.Embeddings {
		if err := sink.Embedding(value); err != nil {
			return err
		}
	}
	for _, value := range snapshot.WorkingMemories {
		if err := sink.WorkingMemory(value); err != nil {
			return err
		}
	}
	for _, value := range snapshot.WorkingMemoryHistory {
		if err := sink.WorkingMemoryRevision(value); err != nil {
			return err
		}
	}
	for _, value := range snapshot.GraphEdges {
		if err := sink.GraphEdge(value); err != nil {
			return err
		}
	}
	for _, value := range snapshot.GraphEdgeHistory {
		if err := sink.GraphEdgeRevision(value); err != nil {
			return err
		}
	}
	for _, value := range snapshot.SourceImports {
		if err := sink.SourceImport(value); err != nil {
			return err
		}
	}
	for _, value := range snapshot.SourceConversations {
		if err := sink.SourceConversation(value); err != nil {
			return err
		}
	}
	for _, value := range snapshot.SourceNodes {
		if err := sink.SourceNode(value); err != nil {
			return err
		}
	}
	for _, value := range snapshot.SourceAssets {
		if err := sink.SourceAsset(value); err != nil {
			return err
		}
	}
	for _, value := range snapshot.Episodes {
		if err := sink.Episode(value); err != nil {
			return err
		}
	}
	for _, value := range snapshot.EpisodeProcessing {
		if err := sink.EpisodeProcessing(value); err != nil {
			return err
		}
	}
	for _, value := range snapshot.InsomniaEpisodes {
		if err := sink.InsomniaEpisode(value); err != nil {
			return err
		}
	}
	return ctx.Err()
}
