package cva

import (
	"context"
	"sort"

	"github.com/Lokee86/continuity-memory/internal/benchmarkdata"
	"github.com/Lokee86/continuity-memory/internal/domain"
)

func (s *Store) streamBenchmarkPrivate(ctx context.Context, options BenchmarkStreamOptions, sink benchmarkdata.Sink, stats *benchmarkdata.StreamStats) error {
	s.mu.RLock()
	var profile *domain.EmbeddingProfile
	if s.embeddingProfile != nil {
		copy := cloneEmbeddingProfile(*s.embeddingProfile)
		profile = &copy
	}
	generations := make([]domain.EmbeddingGeneration, 0, len(s.embeddingGenerations))
	for _, value := range s.embeddingGenerations {
		generations = append(generations, value)
	}
	embeddings := make([]embeddingRecord, 0, len(s.embeddings))
	for _, value := range s.embeddings {
		embeddings = append(embeddings, value)
	}
	imports := make([]domain.SourceImport, 0, len(s.sourceImports))
	for _, value := range s.sourceImports {
		imports = append(imports, value)
	}
	manifests := make([]sourceManifestRef, 0, len(s.sourceBodies))
	for key, sequence := range s.sourceBodies {
		manifests = append(manifests, sourceManifestRef{key: key, sequence: sequence})
	}
	episodes := make([]domain.Episode, 0, len(s.episodes))
	for _, value := range s.episodes {
		episodes = append(episodes, value)
	}
	passes := make([]domain.EpisodeProcessingPass, 0)
	for _, values := range s.episodeProcessing {
		passes = append(passes, values...)
	}
	insomnia := make([]domain.InsomniaEpisode, 0, len(s.insomniaEpisodes))
	for _, value := range s.insomniaEpisodes {
		insomnia = append(insomnia, value)
	}
	s.mu.RUnlock()

	if profile != nil {
		if err := sink.EmbeddingProfile(*profile); err != nil {
			return err
		}
	}
	sort.Slice(generations, func(i, j int) bool { return generations[i].ID < generations[j].ID })
	for _, value := range generations {
		if err := sink.EmbeddingGeneration(value); err != nil {
			return err
		}
	}
	if options.IncludeVectors {
		sort.Slice(embeddings, func(i, j int) bool { return embeddings[i].FragmentID < embeddings[j].FragmentID })
		for _, record := range embeddings {
			payload, err := s.readBody(record.BodySequence)
			if err != nil {
				return err
			}
			value := benchmarkdata.Embedding{
				FragmentID: record.FragmentID, GenerationID: record.GenerationID,
				Model: record.Model, Dimensions: record.Dimensions,
				Encoding:  normalizeVectorEncoding(record.Encoding),
				CreatedAt: record.CreatedAt.UnixNano(), Payload: payload,
			}
			if err := sink.Embedding(value); err != nil {
				return err
			}
			stats.Embeddings++
			stats.VectorPayloadBytes += int64(len(payload))
			stats.Float32EquivalentBytes += int64(record.Dimensions) * 4
		}
	}

	sort.Slice(imports, func(i, j int) bool { return imports[i].ID < imports[j].ID })
	for _, value := range imports {
		if err := sink.SourceImport(value); err != nil {
			return err
		}
		stats.SourceImports++
	}
	sort.Slice(manifests, func(i, j int) bool { return manifests[i].key < manifests[j].key })
	assets := make(map[string]domain.SourceAsset)
	for _, ref := range manifests {
		if err := ctx.Err(); err != nil {
			return err
		}
		body, err := s.readBody(ref.sequence)
		if err != nil {
			return err
		}
		conversations, nodes, manifestAssets, err := decodeBenchmarkSourceBody(ref.key, body)
		if err != nil {
			return err
		}
		for _, conversation := range conversations {
			if err := sink.SourceConversation(conversation); err != nil {
				return err
			}
			stats.SourceConversations++
		}
		for _, node := range nodes {
			if err := sink.SourceNode(node); err != nil {
				return err
			}
			stats.SourceNodes++
		}
		for _, asset := range manifestAssets {
			key := asset.ImportID + "\x00" + asset.SourceMember + "\x00" + asset.SourceAssetID
			if existing, found := assets[key]; found {
				merged, err := mergeBenchmarkSourceAsset(existing, asset)
				if err != nil {
					return err
				}
				assets[key] = merged
				continue
			}
			assets[key] = asset
		}
	}
	assetKeys := make([]string, 0, len(assets))
	for key := range assets {
		assetKeys = append(assetKeys, key)
	}
	sort.Strings(assetKeys)
	for _, key := range assetKeys {
		if err := sink.SourceAsset(assets[key]); err != nil {
			return err
		}
		stats.SourceAssets++
	}

	sort.Slice(episodes, func(i, j int) bool { return episodes[i].Sequence < episodes[j].Sequence })
	for _, value := range episodes {
		if err := sink.Episode(value); err != nil {
			return err
		}
		stats.Episodes++
	}
	sort.Slice(passes, func(i, j int) bool { return passes[i].ID < passes[j].ID })
	for _, value := range passes {
		if err := sink.EpisodeProcessing(value); err != nil {
			return err
		}
	}
	sort.Slice(insomnia, func(i, j int) bool { return insomnia[i].ID < insomnia[j].ID })
	for _, value := range insomnia {
		if err := sink.InsomniaEpisode(value); err != nil {
			return err
		}
	}
	return nil
}
