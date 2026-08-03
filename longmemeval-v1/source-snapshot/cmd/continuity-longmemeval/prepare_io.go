package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"

	"github.com/Lokee86/continuity-memory/internal/domain"
	"github.com/Lokee86/continuity-memory/internal/longmemeval"
)

func writePreparedCase(readerDir, privateDir string, instance longmemeval.Instance, prepared longmemeval.PreparedInstance) error {
	if err := writeJSONPath(filepath.Join(readerDir, "question.json"), instance.ReaderCase()); err != nil {
		return err
	}
	if err := writeJSONLPath(filepath.Join(readerDir, "turns.jsonl"), prepared.Turns); err != nil {
		return err
	}
	if err := writeJSONPath(filepath.Join(privateDir, "case.json"), instance.GoldCase()); err != nil {
		return err
	}
	return writeJSONPath(filepath.Join(privateDir, "provenance.json"), prepared.Provenance)
}

func writeJSONLPath(path string, turns []domain.Turn) error {
	file, err := os.Create(path)
	if err != nil {
		return fmt.Errorf("create %s: %w", path, err)
	}
	defer file.Close()
	writer := bufio.NewWriter(file)
	encoder := json.NewEncoder(writer)
	for _, turn := range turns {
		if err := encoder.Encode(turn); err != nil {
			return fmt.Errorf("write %s: %w", path, err)
		}
	}
	if err := writer.Flush(); err != nil {
		return fmt.Errorf("flush %s: %w", path, err)
	}
	return nil
}

func writeJSONPath(path string, value any) error {
	file, err := os.Create(path)
	if err != nil {
		return fmt.Errorf("create %s: %w", path, err)
	}
	defer file.Close()
	encoder := json.NewEncoder(file)
	encoder.SetIndent("", "  ")
	if err := encoder.Encode(value); err != nil {
		return fmt.Errorf("write %s: %w", path, err)
	}
	return nil
}
