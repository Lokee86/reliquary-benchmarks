package main

import (
	"fmt"
	"strconv"
	"strings"
)

func selectAgentCases(all []caseManifest, selector string, limit int) ([]caseManifest, error) {
	selected := append([]caseManifest(nil), all...)
	if selector != "" {
		selected = nil
		trimmed := strings.TrimSpace(selector)
		ordinal, ordinalErr := strconv.Atoi(strings.TrimLeft(trimmed, "0"))
		if strings.Trim(trimmed, "0") == "" {
			ordinal, ordinalErr = 0, nil
		}
		for _, item := range all {
			if item.QuestionID == trimmed || (ordinalErr == nil && item.Ordinal == ordinal) {
				selected = append(selected, item)
				break
			}
		}
		if len(selected) == 0 {
			return nil, fmt.Errorf("case %q was not found", selector)
		}
	}
	if limit > 0 && limit < len(selected) {
		selected = selected[:limit]
	}
	if len(selected) == 0 {
		return nil, fmt.Errorf("no benchmark cases selected")
	}
	return selected, nil
}
