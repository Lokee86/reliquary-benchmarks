package storagebenchmark

import (
	"encoding/json"
	"testing"
)

func TestDBJSONPostgresPreservesJSONNull(t *testing.T) {
	value, err := dbJSON(DialectPostgres, map[string]string(nil))
	if err != nil {
		t.Fatal(err)
	}
	raw, ok := value.(json.RawMessage)
	if !ok {
		t.Fatalf("value type = %T", value)
	}
	if string(raw) != "null" {
		t.Fatalf("JSON = %q", raw)
	}
}
