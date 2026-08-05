package cva

import (
	"encoding/json"
	"fmt"
	"sort"

	"github.com/Lokee86/continuity-memory/internal/domain"
)

func mergeBenchmarkSourceAsset(left, right domain.SourceAsset) (domain.SourceAsset, error) {
	if left.ImportID != right.ImportID || left.SourceMember != right.SourceMember || left.SourceAssetID != right.SourceAssetID {
		return domain.SourceAsset{}, fmt.Errorf("cva: benchmark source asset identity mismatch")
	}
	merged := left
	var err error
	if merged.OriginalName, err = mergeBenchmarkAssetString("original name", left.OriginalName, right.OriginalName); err != nil {
		return domain.SourceAsset{}, err
	}
	if merged.Digest, err = mergeBenchmarkAssetString("digest", left.Digest, right.Digest); err != nil {
		return domain.SourceAsset{}, err
	}
	if merged.MIME, err = mergeBenchmarkAssetString("MIME", left.MIME, right.MIME); err != nil {
		return domain.SourceAsset{}, err
	}
	if merged.ExtractedPath, err = mergeBenchmarkAssetString("extracted path", left.ExtractedPath, right.ExtractedPath); err != nil {
		return domain.SourceAsset{}, err
	}
	if left.Size != 0 && right.Size != 0 && left.Size != right.Size {
		return domain.SourceAsset{}, fmt.Errorf("cva: conflicting benchmark source asset size for %q", left.SourceAssetID)
	}
	if merged.Size == 0 {
		merged.Size = right.Size
	}
	merged.Missing = left.Missing && right.Missing
	if merged.Conversations, err = mergeBenchmarkStringSetJSON(left.Conversations, right.Conversations); err != nil {
		return domain.SourceAsset{}, fmt.Errorf("cva: merge source asset conversations: %w", err)
	}
	if merged.Messages, err = mergeBenchmarkStringSetJSON(left.Messages, right.Messages); err != nil {
		return domain.SourceAsset{}, fmt.Errorf("cva: merge source asset messages: %w", err)
	}
	return merged, nil
}

func mergeBenchmarkAssetString(field, left, right string) (string, error) {
	if left == "" {
		return right, nil
	}
	if right == "" || left == right {
		return left, nil
	}
	return "", fmt.Errorf("cva: conflicting benchmark source asset %s", field)
}

func mergeBenchmarkStringSetJSON(values ...string) (string, error) {
	set := make(map[string]struct{})
	for _, raw := range values {
		if raw == "" || raw == "null" {
			continue
		}
		var items []string
		if err := json.Unmarshal([]byte(raw), &items); err != nil {
			return "", err
		}
		for _, item := range items {
			set[item] = struct{}{}
		}
	}
	items := make([]string, 0, len(set))
	for item := range set {
		items = append(items, item)
	}
	sort.Strings(items)
	encoded, err := json.Marshal(items)
	if err != nil {
		return "", err
	}
	return string(encoded), nil
}
