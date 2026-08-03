package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"

	"github.com/Lokee86/continuity-memory/internal/domain"
)

func checkPreparedTree(root string, manifest datasetManifest) error {
	readerRoot := filepath.Join(root, "reader")
	privateRoot := filepath.Join(root, "private")
	readerEntries, err := os.ReadDir(readerRoot)
	if err != nil {
		return fmt.Errorf("prepared audit: read reader root: %w", err)
	}
	if len(readerEntries) != manifest.Instances {
		return fmt.Errorf("prepared audit: reader root contains %d entries; expected %d", len(readerEntries), manifest.Instances)
	}
	privateEntries, err := os.ReadDir(privateRoot)
	if err != nil {
		return fmt.Errorf("prepared audit: read private root: %w", err)
	}
	if len(privateEntries) < manifest.Instances+1 || len(privateEntries) > manifest.Instances+2 {
		return fmt.Errorf("prepared audit: private root has unexpected entry count")
	}
	expectedPrivateDirs := make(map[string]struct{}, manifest.Instances)
	for _, item := range manifest.Cases {
		expectedPrivateDirs[fmt.Sprintf("%06d", item.Ordinal)] = struct{}{}
	}
	for _, item := range manifest.Cases {
		ordinal := fmt.Sprintf("%06d", item.Ordinal)
		if err := requireExactFiles(filepath.Join(readerRoot, ordinal), "question.json", "turns.jsonl"); err != nil {
			return err
		}
		if err := requireExactFiles(filepath.Join(privateRoot, ordinal), "case.json", "provenance.json"); err != nil {
			return err
		}
	}
	for _, entry := range privateEntries {
		if entry.IsDir() {
			if _, ok := expectedPrivateDirs[entry.Name()]; !ok {
				return fmt.Errorf("prepared audit: unexpected private directory %q", entry.Name())
			}
			continue
		}
		if entry.Name() != "manifest.json" && entry.Name() != "audit.json" {
			return fmt.Errorf("prepared audit: unexpected private root file %q", entry.Name())
		}
	}
	return nil
}

func requireExactFiles(directory string, names ...string) error {
	entries, err := os.ReadDir(directory)
	if err != nil {
		return fmt.Errorf("prepared audit: read %s: %w", directory, err)
	}
	allowed := make(map[string]struct{}, len(names))
	for _, name := range names {
		allowed[name] = struct{}{}
	}
	if len(entries) != len(allowed) {
		return fmt.Errorf("prepared audit: %s has unexpected entry count", directory)
	}
	for _, entry := range entries {
		if entry.IsDir() {
			return fmt.Errorf("prepared audit: unexpected directory %s", filepath.Join(directory, entry.Name()))
		}
		if _, ok := allowed[entry.Name()]; !ok {
			return fmt.Errorf("prepared audit: unexpected file %s", filepath.Join(directory, entry.Name()))
		}
	}
	return nil
}

func auditTurns(data []byte, conversations map[string]string) (int, error) {
	decoder := json.NewDecoder(bytes.NewReader(data))
	decoder.DisallowUnknownFields()
	sourceIDs := make(map[string]struct{}, len(conversations))
	for _, sourceID := range conversations {
		sourceIDs[sourceID] = struct{}{}
	}
	sequences := make(map[string]int64, len(conversations))
	seenTurns := make(map[string]struct{})
	count := 0
	for {
		var turn domain.Turn
		if err := decoder.Decode(&turn); err == io.EOF {
			break
		} else if err != nil {
			return 0, err
		}
		if err := domain.ValidateTurn(turn); err != nil {
			return 0, err
		}
		if _, exists := conversations[turn.ConversationID]; !exists || !strings.HasPrefix(turn.ConversationID, "session-") || !strings.HasPrefix(turn.ID, "turn-") {
			return 0, fmt.Errorf("turn %d has a non-opaque or unknown identifier", count)
		}
		if _, duplicate := seenTurns[turn.ID]; duplicate {
			return 0, fmt.Errorf("turn %d duplicates id %q", count, turn.ID)
		}
		seenTurns[turn.ID] = struct{}{}
		if _, leaked := sourceIDs[turn.ID]; leaked {
			return 0, fmt.Errorf("turn %d leaks source session identity", count)
		}
		if _, leaked := sourceIDs[turn.ConversationID]; leaked {
			return 0, fmt.Errorf("turn %d conversation leaks source session identity", count)
		}
		if expected := sequences[turn.ConversationID]; turn.Sequence != expected {
			return 0, fmt.Errorf("turn %d has sequence %d; expected %d", count, turn.Sequence, expected)
		}
		sequences[turn.ConversationID]++
		if len(turn.Metadata) != 2 {
			return 0, fmt.Errorf("turn %d has unexpected metadata count", count)
		}
		for key, value := range turn.Metadata {
			if key != "source" && key != "source_session_date" {
				return 0, fmt.Errorf("turn %d has unexpected metadata %q", count, key)
			}
			if _, leaked := sourceIDs[value]; leaked {
				return 0, fmt.Errorf("turn %d metadata leaks source session identity", count)
			}
		}
		count++
	}
	return count, nil
}

func hashReaderFile(hash io.Writer, directory, relative string) ([]byte, error) {
	path := filepath.Join(directory, filepath.Base(relative))
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, fmt.Errorf("prepared audit: read %s: %w", path, err)
	}
	_, _ = io.WriteString(hash, relative)
	_, _ = hash.Write([]byte{0})
	_, _ = hash.Write(data)
	_, _ = hash.Write([]byte{0})
	return data, nil
}

func readStrictJSON(path string, value any) error {
	data, err := os.ReadFile(path)
	if err != nil {
		return fmt.Errorf("read %s: %w", path, err)
	}
	if err := decodeStrict(data, value); err != nil {
		return fmt.Errorf("decode %s: %w", path, err)
	}
	return nil
}

func decodeStrict(data []byte, value any) error {
	decoder := json.NewDecoder(bytes.NewReader(data))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(value); err != nil {
		return err
	}
	if err := decoder.Decode(&struct{}{}); err != io.EOF {
		return fmt.Errorf("unexpected trailing JSON")
	}
	return nil
}
