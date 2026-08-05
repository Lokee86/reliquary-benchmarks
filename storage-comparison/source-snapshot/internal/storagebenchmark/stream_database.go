package storagebenchmark

import (
	"context"
	"database/sql"
)

type StreamWriter struct {
	ctx      context.Context
	tx       *sql.Tx
	dialect  Dialect
	inserts  map[string]*inserter
	finished bool
}

func BeginStream(ctx context.Context, db *sql.DB, dialect Dialect) (*StreamWriter, error) {
	schema, err := schemaFor(dialect)
	if err != nil {
		return nil, err
	}
	tx, err := db.BeginTx(ctx, nil)
	if err != nil {
		return nil, err
	}
	writer := &StreamWriter{ctx: ctx, tx: tx, dialect: dialect, inserts: make(map[string]*inserter)}
	if err = applySchema(ctx, tx, dialect, schema); err != nil {
		_ = tx.Rollback()
		return nil, err
	}
	if dialect == DialectPostgres {
		if _, err = tx.ExecContext(ctx, "SET LOCAL search_path TO continuity_benchmark"); err != nil {
			_ = tx.Rollback()
			return nil, err
		}
	}
	return writer, nil
}

func (w *StreamWriter) Commit() error {
	if w.finished {
		return nil
	}
	w.closeStatements()
	w.finished = true
	return w.tx.Commit()
}

func (w *StreamWriter) Rollback() error {
	if w == nil || w.finished {
		return nil
	}
	w.closeStatements()
	w.finished = true
	return w.tx.Rollback()
}

func (w *StreamWriter) closeStatements() {
	for _, insert := range w.inserts {
		insert.close()
	}
	w.inserts = nil
}

func (w *StreamWriter) row(table string, columns []string, values ...any) error {
	if err := w.ctx.Err(); err != nil {
		return err
	}
	insert := w.inserts[table]
	if insert == nil {
		var err error
		insert, err = prepareInserter(w.ctx, w.tx, w.dialect, table, columns...)
		if err != nil {
			return err
		}
		w.inserts[table] = insert
	}
	return insert.exec(w.ctx, values...)
}
