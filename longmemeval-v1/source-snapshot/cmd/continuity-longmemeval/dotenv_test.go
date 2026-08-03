package main

import (
	"os"
	"path/filepath"
	"testing"
)

func TestLoadDotEnvLoadsMissingValuesWithoutOverwritingEnvironment(t *testing.T) {
	path := filepath.Join(t.TempDir(), ".env")
	if err := os.WriteFile(path, []byte("LME_DOTENV_ALPHA=one\nLME_DOTENV_BETA=\"two words\"\nLME_DOTENV_EXISTING=file\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	t.Setenv("LME_DOTENV_EXISTING", "environment")
	_ = os.Unsetenv("LME_DOTENV_ALPHA")
	_ = os.Unsetenv("LME_DOTENV_BETA")
	t.Cleanup(func() {
		_ = os.Unsetenv("LME_DOTENV_ALPHA")
		_ = os.Unsetenv("LME_DOTENV_BETA")
	})
	if err := loadDotEnv(path); err != nil {
		t.Fatal(err)
	}
	if os.Getenv("LME_DOTENV_ALPHA") != "one" || os.Getenv("LME_DOTENV_BETA") != "two words" {
		t.Fatalf("dotenv values not loaded")
	}
	if os.Getenv("LME_DOTENV_EXISTING") != "environment" {
		t.Fatalf("existing environment was overwritten")
	}
}
