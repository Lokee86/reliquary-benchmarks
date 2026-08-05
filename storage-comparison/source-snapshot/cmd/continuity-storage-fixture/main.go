package main

import (
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"hash/fnv"
	"io"
	"math"
	"os"
	"path/filepath"
	"time"

	"github.com/Lokee86/continuity-memory/internal/domain"
	"github.com/Lokee86/continuity-memory/internal/store/cva"
)

type fixtureReport struct {
	Source          string                `json:"source"`
	Output          string                `json:"output"`
	SourceBytes     int64                 `json:"source_bytes"`
	OutputBytes     int64                 `json:"output_bytes"`
	Fragments       int                   `json:"fragments"`
	Dimensions      int                   `json:"dimensions"`
	Encoding        domain.VectorEncoding `json:"encoding"`
	Model           string                `json:"model"`
	PayloadBytes    int64                 `json:"payload_bytes"`
	CompactionSaved int                   `json:"compaction_saved_bytes"`
}

func main() {
	if err := run(context.Background(), os.Args[1:], os.Stdout); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func run(ctx context.Context, args []string, output io.Writer) error {
	flags := flag.NewFlagSet("continuity-storage-fixture", flag.ContinueOnError)
	source := flags.String("source", "", "source CVA without embeddings")
	destination := flags.String("out", "", "vector-bearing CVA output")
	dimensions := flags.Int("dimensions", 512, "vector dimensions")
	encodingName := flags.String("encoding", "float32", "float32, float16, or int8")
	batchSize := flags.Int("batch-size", 128, "embedding write batch size")
	force := flags.Bool("force", false, "replace an existing output")
	if err := flags.Parse(args); err != nil {
		return err
	}
	if *source == "" || *destination == "" {
		return errors.New("--source and --out are required")
	}
	if *dimensions < 1 || *dimensions > 65536 {
		return errors.New("--dimensions must be between 1 and 65536")
	}
	if *batchSize < 1 || *batchSize > 4096 {
		return errors.New("--batch-size must be between 1 and 4096")
	}
	encoding, err := parseEncoding(*encodingName)
	if err != nil {
		return err
	}
	if err = copyCVA(*source, *destination, *force); err != nil {
		return err
	}
	store, err := cva.Open(cva.Config{Path: *destination})
	if err != nil {
		return err
	}
	defer store.Close()
	stats, err := store.Stats(ctx)
	if err != nil {
		return err
	}
	if stats.Embeddings != 0 {
		return errors.New("source CVA already contains embeddings")
	}
	fragments, err := store.AllFragments(ctx)
	if err != nil {
		return err
	}
	model := fmt.Sprintf("storage-fixture-%s-%dd", *encodingName, *dimensions)
	if err = seedEmbeddings(ctx, store, fragments, model, *dimensions, encoding, *batchSize); err != nil {
		return err
	}
	compaction, err := store.CompactContentBlocks(ctx)
	if err != nil {
		return err
	}
	if _, err = store.Verify(ctx); err != nil {
		return err
	}
	sourceInfo, err := os.Stat(*source)
	if err != nil {
		return err
	}
	outputInfo, err := os.Stat(*destination)
	if err != nil {
		return err
	}
	report := fixtureReport{
		Source: *source, Output: *destination, SourceBytes: sourceInfo.Size(), OutputBytes: outputInfo.Size(),
		Fragments: len(fragments), Dimensions: *dimensions, Encoding: encoding, Model: model,
		PayloadBytes:    int64(len(fragments)) * int64(encodedVectorBytes(*dimensions, encoding)),
		CompactionSaved: compaction.Summary,
	}
	encoder := json.NewEncoder(output)
	encoder.SetIndent("", "  ")
	return encoder.Encode(report)
}

func seedEmbeddings(ctx context.Context, store *cva.Store, fragments []domain.Fragment, model string, dimensions int, encoding domain.VectorEncoding, batchSize int) (err error) {
	if err = store.BeginBulkMutation(); err != nil {
		return err
	}
	defer func() {
		if endErr := store.EndBulkMutation(); err == nil {
			err = endErr
		}
	}()
	for start := 0; start < len(fragments); start += batchSize {
		end := min(start+batchSize, len(fragments))
		batch := make([]domain.Embedding, 0, end-start)
		for _, fragment := range fragments[start:end] {
			claimed, claimErr := store.ClaimFragmentJob(ctx, fragment.ID, cva.JobEmbedding)
			if claimErr != nil {
				return claimErr
			}
			if !claimed {
				return fmt.Errorf("embedding job for fragment %q was not pending", fragment.ID)
			}
			batch = append(batch, domain.Embedding{
				FragmentID: fragment.ID, Model: model, Dimensions: dimensions, Encoding: encoding,
				Vector: deterministicVector(fragment.ID, dimensions), CreatedAt: fixtureTime(fragment),
			})
		}
		if err = store.SaveEmbeddings(ctx, batch); err != nil {
			return err
		}
		for _, embedding := range batch {
			if err = store.CompleteFragmentJob(ctx, embedding.FragmentID, cva.JobEmbedding); err != nil {
				return err
			}
		}
	}
	return nil
}

func deterministicVector(id string, dimensions int) []float32 {
	hash := fnv.New64a()
	_, _ = hash.Write([]byte(id))
	state := hash.Sum64()
	if state == 0 {
		state = 0x9e3779b97f4a7c15
	}
	vector := make([]float32, dimensions)
	norm := float64(0)
	for index := range vector {
		state ^= state << 13
		state ^= state >> 7
		state ^= state << 17
		value := float32(float64(state>>11)/float64(uint64(1)<<53)*2 - 1)
		vector[index] = value
		norm += float64(value * value)
	}
	if norm == 0 {
		vector[0] = 1
		return vector
	}
	scale := float32(1 / math.Sqrt(norm))
	for index := range vector {
		vector[index] *= scale
	}
	return vector
}

func fixtureTime(fragment domain.Fragment) time.Time {
	if fragment.CreatedAt.IsZero() {
		return time.Unix(0, 0).UTC()
	}
	return fragment.CreatedAt.UTC()
}

func parseEncoding(value string) (domain.VectorEncoding, error) {
	switch value {
	case "float32":
		return domain.VectorEncodingFloat32, nil
	case "float16":
		return domain.VectorEncodingFloat16, nil
	case "int8":
		return domain.VectorEncodingInt8, nil
	default:
		return "", errors.New("--encoding must be float32, float16, or int8")
	}
}

func encodedVectorBytes(dimensions int, encoding domain.VectorEncoding) int {
	switch encoding {
	case domain.VectorEncodingFloat16:
		return dimensions * 2
	case domain.VectorEncodingInt8:
		return dimensions + 4
	default:
		return dimensions * 4
	}
}

func copyCVA(source, destination string, force bool) error {
	sourcePath, err := filepath.Abs(source)
	if err != nil {
		return err
	}
	destinationPath, err := filepath.Abs(destination)
	if err != nil {
		return err
	}
	if filepath.Clean(sourcePath) == filepath.Clean(destinationPath) {
		return errors.New("source and output CVA paths must differ")
	}
	if !force {
		if _, err = os.Stat(destinationPath); err == nil {
			return errors.New("output already exists; use --force to replace it")
		} else if !errors.Is(err, os.ErrNotExist) {
			return err
		}
	}
	if err = os.MkdirAll(filepath.Dir(destinationPath), 0o755); err != nil {
		return err
	}
	temporary := destinationPath + ".tmp"
	_ = os.Remove(temporary)
	input, err := os.Open(sourcePath)
	if err != nil {
		return err
	}
	defer input.Close()
	out, err := os.Create(temporary)
	if err != nil {
		return err
	}
	buffer := make([]byte, 8*1024*1024)
	_, copyErr := io.CopyBuffer(out, input, buffer)
	closeErr := out.Close()
	if copyErr != nil || closeErr != nil {
		_ = os.Remove(temporary)
		return errors.Join(copyErr, closeErr)
	}
	if force {
		_ = os.Remove(destinationPath)
	}
	return os.Rename(temporary, destinationPath)
}
