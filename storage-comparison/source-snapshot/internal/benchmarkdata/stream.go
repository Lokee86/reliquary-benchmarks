package benchmarkdata

import "github.com/Lokee86/continuity-memory/internal/domain"

// Sink receives one logical benchmark row at a time. Implementations must
// preserve call order and return the first write error.
type Sink interface {
	Archive(string) error
	Conversation(domain.ConversationSummary) error
	Turn(domain.Turn) error
	Fragment(domain.Fragment) error
	FragmentJob(FragmentJob) error
	Summary(domain.Summary) error
	EmbeddingProfile(domain.EmbeddingProfile) error
	EmbeddingGeneration(domain.EmbeddingGeneration) error
	Embedding(Embedding) error
	WorkingMemory(domain.WorkingMemory) error
	WorkingMemoryRevision(domain.WorkingMemory) error
	GraphEdge(GraphEdge) error
	GraphEdgeRevision(GraphEdge) error
	SourceImport(domain.SourceImport) error
	SourceConversation(domain.SourceConversation) error
	SourceNode(domain.SourceNode) error
	SourceAsset(domain.SourceAsset) error
	Episode(domain.Episode) error
	EpisodeProcessing(domain.EpisodeProcessingPass) error
	InsomniaEpisode(domain.InsomniaEpisode) error
}

type StreamStats struct {
	ArchiveID              string
	Conversations          int
	Turns                  int
	Fragments              int
	Summaries              int
	Embeddings             int
	WorkingMemories        int
	WorkingMemoryRevisions int
	GraphEdges             int
	GraphEdgeRevisions     int
	SourceImports          int
	SourceConversations    int
	SourceNodes            int
	SourceAssets           int
	Episodes               int
	VectorPayloadBytes     int64
	Float32EquivalentBytes int64
}

// Fanout writes each row to every sink. It is useful when SQLite and
// PostgreSQL are populated from the same CVA scan.
type Fanout []Sink
