package benchmarkdata

import "github.com/Lokee86/continuity-memory/internal/domain"

func (f Fanout) each(write func(Sink) error) error {
	for _, sink := range f {
		if err := write(sink); err != nil {
			return err
		}
	}
	return nil
}

func (f Fanout) Archive(value string) error {
	return f.each(func(s Sink) error { return s.Archive(value) })
}
func (f Fanout) Conversation(value domain.ConversationSummary) error {
	return f.each(func(s Sink) error { return s.Conversation(value) })
}
func (f Fanout) Turn(value domain.Turn) error {
	return f.each(func(s Sink) error { return s.Turn(value) })
}
func (f Fanout) Fragment(value domain.Fragment) error {
	return f.each(func(s Sink) error { return s.Fragment(value) })
}
func (f Fanout) FragmentJob(value FragmentJob) error {
	return f.each(func(s Sink) error { return s.FragmentJob(value) })
}
func (f Fanout) Summary(value domain.Summary) error {
	return f.each(func(s Sink) error { return s.Summary(value) })
}
func (f Fanout) EmbeddingProfile(value domain.EmbeddingProfile) error {
	return f.each(func(s Sink) error { return s.EmbeddingProfile(value) })
}
func (f Fanout) EmbeddingGeneration(value domain.EmbeddingGeneration) error {
	return f.each(func(s Sink) error { return s.EmbeddingGeneration(value) })
}
func (f Fanout) Embedding(value Embedding) error {
	return f.each(func(s Sink) error { return s.Embedding(value) })
}
func (f Fanout) WorkingMemory(value domain.WorkingMemory) error {
	return f.each(func(s Sink) error { return s.WorkingMemory(value) })
}
func (f Fanout) WorkingMemoryRevision(value domain.WorkingMemory) error {
	return f.each(func(s Sink) error { return s.WorkingMemoryRevision(value) })
}
func (f Fanout) GraphEdge(value GraphEdge) error {
	return f.each(func(s Sink) error { return s.GraphEdge(value) })
}
func (f Fanout) GraphEdgeRevision(value GraphEdge) error {
	return f.each(func(s Sink) error { return s.GraphEdgeRevision(value) })
}
func (f Fanout) SourceImport(value domain.SourceImport) error {
	return f.each(func(s Sink) error { return s.SourceImport(value) })
}
func (f Fanout) SourceConversation(value domain.SourceConversation) error {
	return f.each(func(s Sink) error { return s.SourceConversation(value) })
}
func (f Fanout) SourceNode(value domain.SourceNode) error {
	return f.each(func(s Sink) error { return s.SourceNode(value) })
}
func (f Fanout) SourceAsset(value domain.SourceAsset) error {
	return f.each(func(s Sink) error { return s.SourceAsset(value) })
}
func (f Fanout) Episode(value domain.Episode) error {
	return f.each(func(s Sink) error { return s.Episode(value) })
}
func (f Fanout) EpisodeProcessing(value domain.EpisodeProcessingPass) error {
	return f.each(func(s Sink) error { return s.EpisodeProcessing(value) })
}
func (f Fanout) InsomniaEpisode(value domain.InsomniaEpisode) error {
	return f.each(func(s Sink) error { return s.InsomniaEpisode(value) })
}

