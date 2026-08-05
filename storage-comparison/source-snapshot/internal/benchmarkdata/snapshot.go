package benchmarkdata

import "github.com/Lokee86/continuity-memory/internal/domain"

// Snapshot is the canonical logical dataset used for storage comparisons.
// It intentionally excludes physical CVA records, indexes, and encryption framing.
type Snapshot struct {
	ArchiveID            string
	Conversations        []domain.ConversationSummary
	Turns                []domain.Turn
	Fragments            []domain.Fragment
	FragmentJobs         []FragmentJob
	Summaries            []domain.Summary
	EmbeddingProfile     *domain.EmbeddingProfile
	EmbeddingGenerations []domain.EmbeddingGeneration
	Embeddings           []Embedding
	WorkingMemories      []domain.WorkingMemory
	WorkingMemoryHistory []domain.WorkingMemory
	GraphEdges           []GraphEdge
	GraphEdgeHistory     []GraphEdge
	SourceImports        []domain.SourceImport
	SourceConversations  []domain.SourceConversation
	SourceNodes          []domain.SourceNode
	SourceAssets         []domain.SourceAsset
	Episodes             []domain.Episode
	EpisodeProcessing    []domain.EpisodeProcessingPass
	InsomniaEpisodes     []domain.InsomniaEpisode
}

type FragmentJob struct {
	FragmentID string
	Job        string
	State      domain.JobState
	Reason     string
	StartedAt  int64
}

// Embedding stores the exact encoded payload currently held by the CVA.
// Payload is nil when vectors were excluded from the extraction.
type Embedding struct {
	FragmentID   string
	GenerationID string
	Model        string
	Dimensions   int
	Encoding     domain.VectorEncoding
	CreatedAt    int64
	Payload      []byte
}

type GraphEdge struct {
	EdgeID          string
	Source          string
	Target          string
	Relation        string
	Lane            string
	Revision        uint64
	MutationID      string
	Confidence      uint32
	Provenance      string
	Pinned          bool
	ProducerVersion string
	Active          bool
	Timestamp       uint64
}
