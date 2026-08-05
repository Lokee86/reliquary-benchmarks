package storagebenchmark

import _ "embed"

//go:embed schema/sqlite.sql
var SQLiteSchema string

//go:embed schema/postgres.sql
var PostgresSchema string
