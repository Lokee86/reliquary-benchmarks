package cva

import (
	"encoding/json"
	"fmt"
	"sort"
	"strconv"
	"strings"

	"github.com/Lokee86/continuity-memory/internal/domain"
)

type sourceManifestRef struct {
	key      string
	sequence uint64
}

func decodeBenchmarkSourceBody(key string, body []byte) ([]domain.SourceConversation, []domain.SourceNode, []domain.SourceAsset, error) {
	if strings.Contains(key, "\x00dag\x00") {
		return decodeBenchmarkSourceDAG(key, body)
	}
	var manifest sourceManifest
	if err := json.Unmarshal(body, &manifest); err != nil {
		return nil, nil, nil, fmt.Errorf("cva: decode benchmark source manifest: %w", err)
	}
	if manifest.Conversation.ImportID == "" || manifest.Conversation.BranchID == "" {
		return nil, nil, nil, errorsSourceIdentity(key)
	}
	return []domain.SourceConversation{manifest.Conversation}, append([]domain.SourceNode(nil), manifest.Nodes...), append([]domain.SourceAsset(nil), manifest.Assets...), nil
}

func decodeBenchmarkSourceDAG(key string, body []byte) ([]domain.SourceConversation, []domain.SourceNode, []domain.SourceAsset, error) {
	var manifest sourceDAGManifest
	if err := json.Unmarshal(body, &manifest); err != nil {
		return nil, nil, nil, fmt.Errorf("cva: decode benchmark source DAG: %w", err)
	}
	branches := append([]domain.SourceBranch(nil), manifest.Branches...)
	sort.Slice(branches, func(i, j int) bool { return branches[i].BranchID < branches[j].BranchID })
	conversations := make([]domain.SourceConversation, 0, len(branches))
	nodes := make([]domain.SourceNode, 0)
	for _, branch := range branches {
		importID := branch.ImportID
		if importID == "" {
			importID = sourceDAGImportID(key)
		}
		conversationID := branch.SourceConversationID
		if conversationID == "" {
			conversationID = manifest.ConversationID
		}
		if importID == "" || branch.BranchID == "" || conversationID == "" || branch.LeafNodeID == "" {
			return nil, nil, nil, errorsSourceIdentity(key)
		}
		path, err := sourceDAGBranchNodes(manifest.Nodes, branch.LeafNodeID)
		if err != nil {
			return nil, nil, nil, fmt.Errorf("cva: expand benchmark source branch %q: %w", branch.BranchID, err)
		}
		metadataJSON := branch.MetadataJSON
		if strings.TrimSpace(metadataJSON) == "" {
			metadataJSON = "{}"
		}
		metadata, err := decodeBenchmarkConversationMetadata(metadataJSON)
		if err != nil {
			return nil, nil, nil, fmt.Errorf("cva: decode benchmark source branch %q metadata: %w", branch.BranchID, err)
		}
		parentNodeID := ""
		if len(path) > 0 {
			parentNodeID = path[len(path)-1].ParentNodeID
		}
		if metadata.ConversationID != "" {
			conversationID = metadata.ConversationID
		}
		conversations = append(conversations, domain.SourceConversation{
			ImportID:             importID,
			BranchID:             branch.BranchID,
			SourceConversationID: conversationID,
			SourceNodeID:         branch.LeafNodeID,
			ParentNodeID:         parentNodeID,
			BranchLeafID:         branch.LeafNodeID,
			Title:                metadata.Title,
			CreateTime:           benchmarkMetadataText(metadata.CreateTime),
			UpdateTime:           benchmarkMetadataText(metadata.UpdateTime),
			ModelSlug:            metadata.DefaultModelSlug,
			Archived:             metadata.Archived,
			Canonical:            branch.Canonical,
			MetadataJSON:         metadataJSON,
		})
		for _, node := range path {
			node.ImportID = importID
			node.BranchID = branch.BranchID
			node.SourceConversationID = conversationID
			nodes = append(nodes, node)
		}
	}
	return conversations, nodes, append([]domain.SourceAsset(nil), manifest.Assets...), nil
}

type benchmarkConversationMetadata struct {
	ConversationID   string `json:"conversation_id"`
	Title            string `json:"title"`
	CreateTime       any    `json:"create_time"`
	UpdateTime       any    `json:"update_time"`
	DefaultModelSlug string `json:"default_model_slug"`
	Archived         bool   `json:"is_archived"`
}

func decodeBenchmarkConversationMetadata(value string) (benchmarkConversationMetadata, error) {
	var metadata benchmarkConversationMetadata
	if err := json.Unmarshal([]byte(value), &metadata); err != nil {
		return benchmarkConversationMetadata{}, err
	}
	return metadata, nil
}

func benchmarkMetadataText(value any) string {
	switch value := value.(type) {
	case nil:
		return ""
	case string:
		return value
	case float64:
		return strconv.FormatFloat(value, 'f', -1, 64)
	default:
		return fmt.Sprint(value)
	}
}

func sourceDAGImportID(key string) string {
	before, _, found := strings.Cut(key, "\x00dag\x00")
	if !found {
		return ""
	}
	return before
}

func errorsSourceIdentity(key string) error {
	return fmt.Errorf("cva: benchmark source manifest %q has incomplete identity", key)
}
