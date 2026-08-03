package main

import (
	"bufio"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"path/filepath"

	"github.com/Lokee86/continuity-memory/internal/domain"
	"github.com/Lokee86/continuity-memory/internal/longmemeval"
)

func main() {
	if len(os.Args) < 2 {
		fatalf("usage: continuity-longmemeval <inspect|prepare|prepare-all|audit|ingest-all|run> [flags]")
	}
	switch os.Args[1] {
	case "inspect":
		inspect(os.Args[2:])
	case "prepare":
		prepare(os.Args[2:])
	case "prepare-all":
		prepareAll(os.Args[2:])
	case "audit":
		auditCommand(os.Args[2:])
	case "ingest-all":
		ingestAll(os.Args[2:])
	case "run":
		runAgentCommand(os.Args[2:])
	default:
		fatalf("unknown command %q", os.Args[1])
	}
}

func inspect(args []string) {
	flags := flag.NewFlagSet("inspect", flag.ExitOnError)
	dataset := flags.String("dataset", "", "path to LongMemEval JSON dataset")
	_ = flags.Parse(args)
	file := openDataset(*dataset)
	defer file.Close()

	instances, sessions, turns := 0, 0, 0
	if err := longmemeval.Scan(file, func(instance longmemeval.Instance) error {
		instances++
		sessions += len(instance.HaystackSessions)
		for _, session := range instance.HaystackSessions {
			turns += len(session)
		}
		return nil
	}); err != nil {
		fatalf("inspect dataset: %v", err)
	}
	writeJSON(os.Stdout, map[string]int{"instances": instances, "sessions": sessions, "turns": turns})
}

func prepare(args []string) {
	flags := flag.NewFlagSet("prepare", flag.ExitOnError)
	dataset := flags.String("dataset", "", "path to LongMemEval JSON dataset")
	questionID := flags.String("question-id", "", "question_id to prepare")
	output := flags.String("output", "", "empty output directory")
	_ = flags.Parse(args)
	if *output == "" {
		fatalf("prepare: -output is required")
	}
	if entries, err := os.ReadDir(*output); err == nil && len(entries) != 0 {
		fatalf("prepare: output directory must be empty")
	} else if err != nil && !os.IsNotExist(err) {
		fatalf("prepare: inspect output directory: %v", err)
	}
	readerDir := filepath.Join(*output, "reader")
	privateDir := filepath.Join(*output, "private")
	if err := os.MkdirAll(readerDir, 0o755); err != nil {
		fatalf("prepare: create reader directory: %v", err)
	}
	if err := os.MkdirAll(privateDir, 0o700); err != nil {
		fatalf("prepare: create private directory: %v", err)
	}

	file := openDataset(*dataset)
	instance, err := longmemeval.Find(file, *questionID)
	file.Close()
	if err != nil {
		fatalf("prepare: %v", err)
	}
	prepared, err := longmemeval.Prepare(instance)
	if err != nil {
		fatalf("prepare: %v", err)
	}
	writeJSONFile(filepath.Join(readerDir, "question.json"), instance.ReaderCase())
	writeJSONL(filepath.Join(readerDir, "turns.jsonl"), prepared.Turns)
	writeJSONFile(filepath.Join(privateDir, "case.json"), instance.GoldCase())
	writeJSONFile(filepath.Join(privateDir, "provenance.json"), prepared.Provenance)
	writeJSON(os.Stdout, map[string]any{
		"question_id": instance.QuestionID,
		"sessions":    len(prepared.Provenance),
		"turns":       len(prepared.Turns),
		"output":      *output,
	})
}

func openDataset(path string) *os.File {
	if path == "" {
		fatalf("-dataset is required")
	}
	file, err := os.Open(path)
	if err != nil {
		fatalf("open dataset: %v", err)
	}
	return file
}

func writeJSONFile(path string, value any) {
	file, err := os.Create(path)
	if err != nil {
		fatalf("create %s: %v", path, err)
	}
	defer file.Close()
	writeJSON(file, value)
}

func writeJSONL(path string, values []domain.Turn) {
	file, err := os.Create(path)
	if err != nil {
		fatalf("create %s: %v", path, err)
	}
	defer file.Close()
	writer := bufio.NewWriter(file)
	defer writer.Flush()
	encoder := json.NewEncoder(writer)
	for _, item := range values {
		if err := encoder.Encode(item); err != nil {
			fatalf("write %s: %v", path, err)
		}
	}
}

func writeJSON(file *os.File, value any) {
	encoder := json.NewEncoder(file)
	encoder.SetIndent("", "  ")
	if err := encoder.Encode(value); err != nil {
		fatalf("write JSON: %v", err)
	}
}

func fatalf(format string, args ...any) {
	fmt.Fprintf(os.Stderr, format+"\n", args...)
	os.Exit(1)
}
