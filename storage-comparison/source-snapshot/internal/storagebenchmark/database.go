package storagebenchmark

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"time"

	"github.com/Lokee86/continuity-memory/internal/benchmarkdata"
	_ "github.com/jackc/pgx/v5/stdlib"
	_ "modernc.org/sqlite"
)

type Dialect string

const (
	DialectSQLite   Dialect = "sqlite"
	DialectPostgres Dialect = "postgres"
)

func OpenSQLite(path string) (*sql.DB, error) {
	if path == "" {
		return nil, errors.New("storage benchmark: SQLite path is required")
	}
	db, err := sql.Open("sqlite", path)
	if err != nil {
		return nil, err
	}
	db.SetMaxOpenConns(1)
	if _, err = db.Exec("PRAGMA foreign_keys = ON"); err != nil {
		_ = db.Close()
		return nil, err
	}
	return db, nil
}

func OpenPostgres(dsn string) (*sql.DB, error) {
	if dsn == "" {
		return nil, errors.New("storage benchmark: PostgreSQL DSN is required")
	}
	return sql.Open("pgx", dsn)
}

func Populate(ctx context.Context, db *sql.DB, dialect Dialect, snapshot benchmarkdata.Snapshot) error {
	writer, err := BeginStream(ctx, db, dialect)
	if err != nil {
		return err
	}
	defer writer.Rollback()
	if err = benchmarkdata.EmitSnapshot(ctx, snapshot, writer); err != nil {
		return err
	}
	return writer.Commit()
}

func applySchema(ctx context.Context, tx *sql.Tx, dialect Dialect, schema string) error {
	for _, statement := range strings.Split(schema, ";") {
		statement = strings.TrimSpace(statement)
		if statement == "" {
			continue
		}
		if _, err := tx.ExecContext(ctx, statement); err != nil {
			return fmt.Errorf("storage benchmark: apply %s schema statement: %w", dialect, err)
		}
	}
	return nil
}

func schemaFor(dialect Dialect) (string, error) {
	switch dialect {
	case DialectSQLite:
		return SQLiteSchema, nil
	case DialectPostgres:
		return PostgresSchema, nil
	default:
		return "", fmt.Errorf("storage benchmark: unsupported dialect %q", dialect)
	}
}

type inserter struct {
	stmt *sql.Stmt
}

func prepareInserter(ctx context.Context, tx *sql.Tx, dialect Dialect, table string, columns ...string) (*inserter, error) {
	values := make([]string, len(columns))
	for index := range values {
		if dialect == DialectPostgres {
			values[index] = fmt.Sprintf("$%d", index+1)
		} else {
			values[index] = "?"
		}
	}
	query := fmt.Sprintf("INSERT INTO %s (%s) VALUES (%s)", table, strings.Join(columns, ", "), strings.Join(values, ", "))
	stmt, err := tx.PrepareContext(ctx, query)
	if err != nil {
		return nil, err
	}
	return &inserter{stmt: stmt}, nil
}

func (i *inserter) exec(ctx context.Context, values ...any) error {
	_, err := i.stmt.ExecContext(ctx, values...)
	return err
}

func (i *inserter) close() { _ = i.stmt.Close() }

func dbJSON(dialect Dialect, value any) (any, error) {
	encoded, err := json.Marshal(value)
	if err != nil {
		return nil, err
	}
	if dialect == DialectPostgres {
		return json.RawMessage(encoded), nil
	}
	return string(encoded), nil
}

func dbTime(dialect Dialect, value time.Time) any {
	if value.IsZero() {
		return nil
	}
	value = value.UTC()
	if dialect == DialectSQLite {
		return value.Format(time.RFC3339Nano)
	}
	return value
}

func dbNanoTime(dialect Dialect, value int64) any {
	if value <= 0 {
		return nil
	}
	return dbTime(dialect, time.Unix(0, value))
}
