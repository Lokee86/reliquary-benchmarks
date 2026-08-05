package cva

import (
	"encoding/json"
	"reflect"
	"testing"

	"github.com/Lokee86/continuity-memory/internal/domain"
)

func TestMergeBenchmarkSourceAssetUnionsReferences(t *testing.T) {
	left := domain.SourceAsset{
		ImportID: "import-1", SourceMember: "file.bin", SourceAssetID: "file-1",
		OriginalName: "file.bin", Digest: "abc", Size: 12, MIME: "application/octet-stream",
		ExtractedPath: "assets/file.bin", Conversations: `["conversation-2"]`, Messages: `["message-2"]`,
	}
	right := left
	right.Conversations = `["conversation-1","conversation-2"]`
	right.Messages = `["message-1"]`
	merged, err := mergeBenchmarkSourceAsset(left, right)
	if err != nil {
		t.Fatal(err)
	}
	var conversations, messages []string
	if err := json.Unmarshal([]byte(merged.Conversations), &conversations); err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal([]byte(merged.Messages), &messages); err != nil {
		t.Fatal(err)
	}
	if !reflect.DeepEqual(conversations, []string{"conversation-1", "conversation-2"}) {
		t.Fatalf("conversations = %v", conversations)
	}
	if !reflect.DeepEqual(messages, []string{"message-1", "message-2"}) {
		t.Fatalf("messages = %v", messages)
	}
}

func TestMergeBenchmarkSourceAssetRejectsConflictingMetadata(t *testing.T) {
	left := domain.SourceAsset{ImportID: "import-1", SourceMember: "file.bin", SourceAssetID: "file-1", Digest: "abc"}
	right := left
	right.Digest = "def"
	if _, err := mergeBenchmarkSourceAsset(left, right); err == nil {
		t.Fatal("expected conflicting digest error")
	}
}
