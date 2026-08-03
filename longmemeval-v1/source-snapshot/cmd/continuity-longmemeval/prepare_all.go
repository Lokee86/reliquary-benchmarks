package main

import (
	"crypto/sha256"
	"encoding/hex"
	"flag"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"sort"
	"time"

	"github.com/Lokee86/continuity-memory/internal/longmemeval"
)

type datasetManifest struct {
	SchemaVersion   int            `json:"schema_version"`
	DatasetFile     string         `json:"dataset_file"`
	DatasetRevision string         `json:"dataset_revision"`
	DatasetSHA256   string         `json:"dataset_sha256"`
	DatasetBytes    int64          `json:"dataset_bytes"`
	PreparedAt      time.Time      `json:"prepared_at"`
	Instances       int            `json:"instances"`
	Sessions        int            `json:"sessions"`
	Turns           int            `json:"turns"`
	QuestionTypes   map[string]int `json:"question_types"`
	ReaderSHA256    string         `json:"reader_sha256"`
	AuditPassed     bool           `json:"audit_passed"`
	Cases           []caseManifest `json:"cases"`
}

type caseManifest struct {
	Ordinal      int    `json:"ordinal"`
	QuestionID   string `json:"question_id"`
	QuestionType string `json:"question_type"`
	Sessions     int    `json:"sessions"`
	Turns        int    `json:"turns"`
}

func prepareAll(args []string) {
	flags := flag.NewFlagSet("prepare-all", flag.ExitOnError)
	dataset := flags.String("dataset", "", "path to LongMemEval JSON dataset")
	revision := flags.String("dataset-revision", "", "pinned source dataset revision")
	output := flags.String("output", "", "new output directory")
	expected := flags.Int("expected-instances", 500, "required instance count; zero disables the check")
	_ = flags.Parse(args)
	manifest, err := prepareDataset(*dataset, *revision, *output, *expected)
	if err != nil {
		fatalf("prepare-all: %v", err)
	}
	writeJSON(os.Stdout, map[string]any{
		"dataset_sha256": manifest.DatasetSHA256,
		"instances":      manifest.Instances,
		"sessions":       manifest.Sessions,
		"turns":          manifest.Turns,
		"output":         *output,
	})
}

func prepareDataset(dataset, revision, output string, expectedInstances int) (datasetManifest, error) {
	if dataset == "" || revision == "" || output == "" {
		return datasetManifest{}, fmt.Errorf("-dataset, -dataset-revision, and -output are required")
	}
	if _, err := os.Stat(output); err == nil {
		return datasetManifest{}, fmt.Errorf("output path already exists")
	} else if !os.IsNotExist(err) {
		return datasetManifest{}, fmt.Errorf("inspect output path: %w", err)
	}
	file, err := os.Open(dataset)
	if err != nil {
		return datasetManifest{}, fmt.Errorf("open dataset: %w", err)
	}
	defer file.Close()
	info, err := file.Stat()
	if err != nil {
		return datasetManifest{}, fmt.Errorf("stat dataset: %w", err)
	}

	partial := fmt.Sprintf("%s.partial-%d", output, os.Getpid())
	if err := os.RemoveAll(partial); err != nil {
		return datasetManifest{}, fmt.Errorf("clear partial output: %w", err)
	}
	defer os.RemoveAll(partial)
	readerRoot := filepath.Join(partial, "reader")
	privateRoot := filepath.Join(partial, "private")
	if err := os.MkdirAll(readerRoot, 0o755); err != nil {
		return datasetManifest{}, fmt.Errorf("create reader output: %w", err)
	}
	if err := os.MkdirAll(privateRoot, 0o700); err != nil {
		return datasetManifest{}, fmt.Errorf("create private output: %w", err)
	}

	manifest := datasetManifest{SchemaVersion: 1, DatasetFile: filepath.Base(dataset), DatasetRevision: revision,
		DatasetBytes: info.Size(), PreparedAt: time.Now().UTC(), QuestionTypes: make(map[string]int)}
	hash := sha256.New()
	err = longmemeval.Scan(io.TeeReader(file, hash), func(instance longmemeval.Instance) error {
		prepared, err := longmemeval.Prepare(instance)
		if err != nil {
			return err
		}
		if err := longmemeval.AuditPrepared(instance, prepared); err != nil {
			return err
		}
		manifest.Instances++
		ordinal := fmt.Sprintf("%06d", manifest.Instances)
		readerDir := filepath.Join(readerRoot, ordinal)
		privateDir := filepath.Join(privateRoot, ordinal)
		if err := os.MkdirAll(readerDir, 0o755); err != nil {
			return err
		}
		if err := os.MkdirAll(privateDir, 0o700); err != nil {
			return err
		}
		if err := writePreparedCase(readerDir, privateDir, instance, prepared); err != nil {
			return err
		}
		manifest.Sessions += len(prepared.Provenance)
		manifest.Turns += len(prepared.Turns)
		manifest.QuestionTypes[instance.QuestionType]++
		manifest.Cases = append(manifest.Cases, caseManifest{Ordinal: manifest.Instances, QuestionID: instance.QuestionID,
			QuestionType: instance.QuestionType, Sessions: len(prepared.Provenance), Turns: len(prepared.Turns)})
		return nil
	})
	if err != nil {
		return datasetManifest{}, err
	}
	if expectedInstances > 0 && manifest.Instances != expectedInstances {
		return datasetManifest{}, fmt.Errorf("dataset contains %d instances; expected %d", manifest.Instances, expectedInstances)
	}
	manifest.DatasetSHA256 = hex.EncodeToString(hash.Sum(nil))
	sort.Slice(manifest.Cases, func(i, j int) bool { return manifest.Cases[i].Ordinal < manifest.Cases[j].Ordinal })
	manifestPath := filepath.Join(privateRoot, "manifest.json")
	if err := writeJSONPath(manifestPath, manifest); err != nil {
		return datasetManifest{}, err
	}
	audit, err := auditPreparedRoot(partial)
	if err != nil {
		return datasetManifest{}, err
	}
	manifest.ReaderSHA256 = audit.ReaderSHA256
	manifest.AuditPassed = true
	if err := writeJSONPath(manifestPath, manifest); err != nil {
		return datasetManifest{}, err
	}
	if err := writeJSONPath(filepath.Join(privateRoot, "audit.json"), audit); err != nil {
		return datasetManifest{}, err
	}
	if err := os.Rename(partial, output); err != nil {
		return datasetManifest{}, fmt.Errorf("publish prepared dataset: %w", err)
	}
	return manifest, nil
}
