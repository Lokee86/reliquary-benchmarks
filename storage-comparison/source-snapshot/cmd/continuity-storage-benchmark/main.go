package main

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"path/filepath"

	"github.com/Lokee86/continuity-memory/internal/benchmarkdata"
	"github.com/Lokee86/continuity-memory/internal/storagebenchmark"
	"github.com/Lokee86/continuity-memory/internal/store/cva"
)

func main() {
	if err := run(context.Background(), os.Args[1:], os.Stdout); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func run(ctx context.Context, args []string, output io.Writer) error {
	flags := flag.NewFlagSet("continuity-storage-benchmark", flag.ContinueOnError)
	cvaPath := flags.String("cva", "", "source CVA path")
	sqlitePath := flags.String("sqlite", "", "SQLite output path")
	postgresDSN := flags.String("postgres", "", "PostgreSQL connection string")
	includeVectors := flags.Bool("include-vectors", false, "copy encoded embedding payloads")
	includeHistory := flags.Bool("include-history", false, "copy retained working-memory and graph revisions")
	if err := flags.Parse(args); err != nil {
		return err
	}
	if *cvaPath == "" {
		return errors.New("--cva is required")
	}
	if *sqlitePath == "" && *postgresDSN == "" {
		return errors.New("at least one of --sqlite or --postgres is required")
	}
	info, err := os.Stat(*cvaPath)
	if err != nil {
		return fmt.Errorf("stat CVA: %w", err)
	}
	if !info.Mode().IsRegular() {
		return errors.New("--cva must name a regular file")
	}

	store, err := cva.Open(cva.Config{Path: *cvaPath})
	if err != nil {
		return err
	}
	defer func() {
		if store != nil {
			_ = store.Close()
		}
	}()

	var sqliteDB, postgresDB *sql.DB
	var sqliteWriter, postgresWriter *storagebenchmark.StreamWriter
	rollback := func() {
		if sqliteWriter != nil {
			_ = sqliteWriter.Rollback()
		}
		if postgresWriter != nil {
			_ = postgresWriter.Rollback()
		}
	}
	defer rollback()

	var sinks []benchmarkdata.Sink
	if *sqlitePath != "" {
		sqliteDB, sqliteWriter, err = beginSQLite(ctx, *cvaPath, *sqlitePath)
		if err != nil {
			return err
		}
		defer sqliteDB.Close()
		sinks = append(sinks, sqliteWriter)
	}
	if *postgresDSN != "" {
		postgresDB, err = storagebenchmark.OpenPostgres(*postgresDSN)
		if err != nil {
			return err
		}
		defer postgresDB.Close()
		if err = postgresDB.PingContext(ctx); err != nil {
			return err
		}
		postgresWriter, err = storagebenchmark.BeginStream(ctx, postgresDB, storagebenchmark.DialectPostgres)
		if err != nil {
			return err
		}
		sinks = append(sinks, postgresWriter)
	}

	stats, err := store.StreamBenchmark(ctx, cva.BenchmarkStreamOptions{
		IncludeVectors: *includeVectors,
		IncludeHistory: *includeHistory,
	}, benchmarkdata.Fanout(sinks))
	if err != nil {
		return err
	}
	if err = store.Close(); err != nil {
		return err
	}
	store = nil
	if sqliteWriter != nil {
		if err = sqliteWriter.Commit(); err != nil {
			return err
		}
		sqliteWriter = nil
	}
	if postgresWriter != nil {
		if err = postgresWriter.Commit(); err != nil {
			return err
		}
		postgresWriter = nil
	}

	report := storagebenchmark.NewStreamReport(stats, info.Size(), *includeVectors, *includeHistory)
	if sqliteDB != nil {
		sqliteInfo, err := os.Stat(*sqlitePath)
		if err != nil {
			return err
		}
		metrics, err := storagebenchmark.SQLiteMetrics(ctx, sqliteDB, sqliteInfo.Size())
		if err != nil {
			return err
		}
		report.SQLite = &metrics
	}
	if postgresDB != nil {
		metrics, err := storagebenchmark.PostgresMetrics(ctx, postgresDB)
		if err != nil {
			return err
		}
		report.Postgres = &metrics
	}
	encoder := json.NewEncoder(output)
	encoder.SetIndent("", "  ")
	return encoder.Encode(report)
}

func beginSQLite(ctx context.Context, cvaPath, sqlitePath string) (*sql.DB, *storagebenchmark.StreamWriter, error) {
	cvaAbsolute, err := filepath.Abs(cvaPath)
	if err != nil {
		return nil, nil, err
	}
	sqliteAbsolute, err := filepath.Abs(sqlitePath)
	if err != nil {
		return nil, nil, err
	}
	if filepath.Clean(cvaAbsolute) == filepath.Clean(sqliteAbsolute) {
		return nil, nil, errors.New("SQLite output cannot overwrite the CVA")
	}
	if err = os.MkdirAll(filepath.Dir(sqliteAbsolute), 0o755); err != nil {
		return nil, nil, err
	}
	if err = os.Remove(sqliteAbsolute); err != nil && !errors.Is(err, os.ErrNotExist) {
		return nil, nil, err
	}
	db, err := storagebenchmark.OpenSQLite(sqliteAbsolute)
	if err != nil {
		return nil, nil, err
	}
	writer, err := storagebenchmark.BeginStream(ctx, db, storagebenchmark.DialectSQLite)
	if err != nil {
		_ = db.Close()
		return nil, nil, err
	}
	return db, writer, nil
}
