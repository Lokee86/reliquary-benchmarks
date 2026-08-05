package cva

import (
	"encoding/json"
	"testing"

	"github.com/Lokee86/continuity-memory/internal/domain"
)

func TestDecodeBenchmarkSourceBodyExpandsDAGBranches(t *testing.T) {
	metadata := `{"conversation_id":"conversation-1","title":"Benchmark","create_time":123.5,"update_time":"2026-08-05T00:00:00Z","default_model_slug":"model-1","is_archived":true}`
	manifest := sourceDAGManifest{
		ConversationID: "conversation-1",
		Nodes: []domain.SourceNode{
			{ImportID: "import-1", SourceConversationID: "conversation-1", ConversationNodeKey: "conversation-1/root", NodeID: "root"},
			{ImportID: "import-1", SourceConversationID: "conversation-1", ConversationNodeKey: "conversation-1/leaf-a", NodeID: "leaf-a", ParentNodeID: "root"},
			{ImportID: "import-1", SourceConversationID: "conversation-1", ConversationNodeKey: "conversation-1/leaf-b", NodeID: "leaf-b", ParentNodeID: "root"},
		},
		Branches: []domain.SourceBranch{
			{ImportID: "import-1", SourceConversationID: "conversation-1", BranchID: "branch-b", LeafNodeID: "leaf-b", MetadataJSON: metadata},
			{ImportID: "import-1", SourceConversationID: "conversation-1", BranchID: "branch-a", LeafNodeID: "leaf-a", Canonical: true, MetadataJSON: metadata},
		},
		Assets: []domain.SourceAsset{{ImportID: "import-1", SourceMember: "asset.bin", SourceAssetID: "asset-1"}},
	}
	body, err := json.Marshal(manifest)
	if err != nil {
		t.Fatal(err)
	}
	conversations, nodes, assets, err := decodeBenchmarkSourceBody("import-1\x00dag\x00conversation-1", body)
	if err != nil {
		t.Fatal(err)
	}
	if len(conversations) != 2 {
		t.Fatalf("conversations = %d, want 2", len(conversations))
	}
	if conversations[0].BranchID != "branch-a" || !conversations[0].Canonical {
		t.Fatalf("first conversation = %#v", conversations[0])
	}
	if conversations[0].Title != "Benchmark" || conversations[0].CreateTime != "123.5" || conversations[0].ModelSlug != "model-1" || !conversations[0].Archived {
		t.Fatalf("conversation metadata = %#v", conversations[0])
	}
	if len(nodes) != 4 {
		t.Fatalf("nodes = %d, want 4", len(nodes))
	}
	for _, node := range nodes {
		if node.BranchID == "" || node.ImportID != "import-1" || node.SourceConversationID != "conversation-1" {
			t.Fatalf("expanded node = %#v", node)
		}
	}
	if len(assets) != 1 || assets[0].SourceAssetID != "asset-1" {
		t.Fatalf("assets = %#v", assets)
	}
}
