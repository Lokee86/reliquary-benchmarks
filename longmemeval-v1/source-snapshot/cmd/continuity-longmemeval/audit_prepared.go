package main

import (
	"crypto/sha256"
	"encoding/hex"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"time"

	"github.com/Lokee86/continuity-memory/internal/longmemeval"
)

type preparedAudit struct {
	SchemaVersion int       `json:"schema_version"`
	AuditedAt     time.Time `json:"audited_at"`
	Instances     int       `json:"instances"`
	Sessions      int       `json:"sessions"`
	Turns         int       `json:"turns"`
	ReaderSHA256  string    `json:"reader_sha256"`
	Passed        bool      `json:"passed"`
}

func auditCommand(args []string) {
	flags := flag.NewFlagSet("audit", flag.ExitOnError)
	prepared := flags.String("prepared", "", "prepared LongMemEval corpus root")
	_ = flags.Parse(args)
	if *prepared == "" {
		fatalf("audit: -prepared is required")
	}
	report, err := auditPreparedRoot(*prepared)
	if err != nil {
		fatalf("audit: %v", err)
	}
	var manifest datasetManifest
	if err := readStrictJSON(filepath.Join(*prepared, "private", "manifest.json"), &manifest); err != nil {
		fatalf("audit: %v", err)
	}
	if manifest.ReaderSHA256 != "" && manifest.ReaderSHA256 != report.ReaderSHA256 {
		fatalf("audit: reader corpus hash changed: manifest=%s actual=%s", manifest.ReaderSHA256, report.ReaderSHA256)
	}
	if err := writeJSONPath(filepath.Join(*prepared, "private", "audit.json"), report); err != nil {
		fatalf("audit: %v", err)
	}
	writeJSON(os.Stdout, report)
}

func auditPreparedRoot(root string) (preparedAudit, error) {
	var manifest datasetManifest
	if err := readStrictJSON(filepath.Join(root, "private", "manifest.json"), &manifest); err != nil {
		return preparedAudit{}, err
	}
	if manifest.SchemaVersion != 1 || manifest.Instances != len(manifest.Cases) {
		return preparedAudit{}, fmt.Errorf("prepared audit: invalid manifest")
	}
	if err := checkPreparedTree(root, manifest); err != nil {
		return preparedAudit{}, err
	}
	hash := sha256.New()
	report := preparedAudit{SchemaVersion: 1, AuditedAt: time.Now().UTC()}
	for _, item := range manifest.Cases {
		ordinal := fmt.Sprintf("%06d", item.Ordinal)
		readerDir := filepath.Join(root, "reader", ordinal)
		privateDir := filepath.Join(root, "private", ordinal)

		questionBytes, err := hashReaderFile(hash, readerDir, ordinal+"/question.json")
		if err != nil {
			return preparedAudit{}, err
		}
		var readerCase longmemeval.ReaderCase
		if err := decodeStrict(questionBytes, &readerCase); err != nil {
			return preparedAudit{}, fmt.Errorf("prepared audit: reader case %s: %w", ordinal, err)
		}
		var gold longmemeval.GoldCase
		if err := readStrictJSON(filepath.Join(privateDir, "case.json"), &gold); err != nil {
			return preparedAudit{}, err
		}
		if gold.QuestionID != item.QuestionID || gold.QuestionType != item.QuestionType ||
			gold.Question != readerCase.Question || gold.QuestionDate != readerCase.QuestionDate {
			return preparedAudit{}, fmt.Errorf("prepared audit: case %s reader/private mismatch", ordinal)
		}

		var provenance []longmemeval.SessionProvenance
		if err := readStrictJSON(filepath.Join(privateDir, "provenance.json"), &provenance); err != nil {
			return preparedAudit{}, err
		}
		if len(provenance) != item.Sessions {
			return preparedAudit{}, fmt.Errorf("prepared audit: case %s session count mismatch", ordinal)
		}
		sources := make(map[string]string, len(provenance))
		for _, entry := range provenance {
			if _, exists := sources[entry.ConversationID]; exists {
				return preparedAudit{}, fmt.Errorf("prepared audit: case %s duplicate conversation id", ordinal)
			}
			sources[entry.ConversationID] = entry.SourceSessionID
		}

		turnBytes, err := hashReaderFile(hash, readerDir, ordinal+"/turns.jsonl")
		if err != nil {
			return preparedAudit{}, err
		}
		turns, err := auditTurns(turnBytes, sources)
		if err != nil {
			return preparedAudit{}, fmt.Errorf("prepared audit: case %s: %w", ordinal, err)
		}
		if turns != item.Turns {
			return preparedAudit{}, fmt.Errorf("prepared audit: case %s turn count mismatch", ordinal)
		}
		report.Instances++
		report.Sessions += len(provenance)
		report.Turns += turns
	}
	if report.Instances != manifest.Instances || report.Sessions != manifest.Sessions || report.Turns != manifest.Turns {
		return preparedAudit{}, fmt.Errorf("prepared audit: aggregate counts do not match manifest")
	}
	report.ReaderSHA256 = hex.EncodeToString(hash.Sum(nil))
	report.Passed = true
	return report, nil
}
