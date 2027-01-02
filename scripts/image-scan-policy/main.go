package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"regexp"
	"slices"
	"strconv"
	"strings"

	"github.com/google/osv-scalibr/semantic"
	cvss20 "github.com/pandatix/go-cvss/20"
	cvss30 "github.com/pandatix/go-cvss/30"
	cvss31 "github.com/pandatix/go-cvss/31"
	cvss40 "github.com/pandatix/go-cvss/40"
)

type packageInfo struct {
	Name      string `json:"name"`
	Ecosystem string `json:"ecosystem"`
	Version   string `json:"version"`
}

type blocker struct {
	packageInfo
	Score float64  `json:"score"`
	IDs   []string `json:"ids"`
}

type packageFindings struct {
	Package packageInfo
	Groups  []struct {
		IDs         []string
		MaxSeverity string `json:"max_severity"`
	}
	Vulnerabilities []struct {
		ID       string
		Affected []struct {
			Package  packageInfo
			Versions []string
			Ranges   []affectedRange
			Severity []struct{ Type, Score string }
		}
	}
}

type affectedRange struct {
	Type   string
	Events []struct {
		Introduced, Fixed, Limit string
		LastAffected             string `json:"last_affected"`
	}
}

var pythonNameSeparators = regexp.MustCompile(`[-_.]+`)

func (pkg packageInfo) normalizedName() string {
	if pkg.Ecosystem == "PyPI" {
		return pythonNameSeparators.ReplaceAllString(strings.ToLower(pkg.Name), "-")
	}
	return pkg.Name
}

func (r affectedRange) evaluate(pkg packageInfo) (applies, hasFix bool) {
	if (r.Type != "ECOSYSTEM" && r.Type != "SEMVER") || pkg.Version == "" {
		return false, false
	}
	ecosystem := pkg.Ecosystem
	if r.Type == "SEMVER" {
		ecosystem = "Go" // Use SemVer order regardless of the package ecosystem.
	}
	installed, err := semantic.Parse(pkg.Version, ecosystem)
	if err != nil {
		return false, false
	}

	type transition struct {
		version semantic.Version
		kind    string
	}
	var transitions []transition
	var affected, hasLimit, beforeLimit bool
	for _, event := range r.Events {
		var version, kind string
		switch {
		case event.Limit != "":
			hasLimit = true
			order, err := installed.CompareStr(event.Limit)
			beforeLimit = beforeLimit || event.Limit == "*" || (err == nil && order < 0)
			continue
		case event.Introduced == "0":
			affected = true
			continue
		case event.Introduced != "":
			version, kind = event.Introduced, "introduced"
		case event.Fixed != "":
			version, kind = event.Fixed, "fixed"
		case event.LastAffected != "":
			version, kind = event.LastAffected, "last_affected"
		default:
			continue
		}
		parsed, err := semantic.Parse(version, ecosystem)
		if err != nil {
			return false, false
		}
		transitions = append(transitions, transition{parsed, kind})
	}
	if hasLimit && !beforeLimit {
		return false, false
	}
	// OSV permits unsorted events. All versions here use the same comparator.
	slices.SortStableFunc(transitions, func(a, b transition) int {
		order, _ := a.version.Compare(b.version)
		return order
	})
	for _, event := range transitions {
		order, _ := installed.Compare(event.version)
		if order < 0 {
			if affected && event.kind == "introduced" {
				continue // A repeated start does not end the current range.
			}
			return affected, affected && event.kind == "fixed"
		}
		if order == 0 && event.kind == "last_affected" {
			continue
		}
		affected = event.kind == "introduced"
	}
	return affected, false
}

func cvssScore(kind, vector string) float64 {
	switch {
	case kind == "CVSS_V2":
		if v, err := cvss20.ParseVector(vector); err == nil {
			return v.BaseScore()
		}
	case kind == "CVSS_V3" && strings.HasPrefix(vector, "CVSS:3.0/"):
		if v, err := cvss30.ParseVector(vector); err == nil {
			return v.BaseScore()
		}
	case kind == "CVSS_V3" && strings.HasPrefix(vector, "CVSS:3.1/"):
		if v, err := cvss31.ParseVector(vector); err == nil {
			return v.BaseScore()
		}
	case kind == "CVSS_V4":
		if v, err := cvss40.ParseVector(vector); err == nil {
			return v.Score()
		}
	}
	return 0
}

func findBlockers(data []byte) ([]blocker, error) {
	var report struct{ Results json.RawMessage }
	if err := json.Unmarshal(data, &report); err != nil {
		return nil, err
	}
	if report.Results == nil {
		return nil, errors.New("OSV image report is missing results")
	}
	var results []struct{ Packages []packageFindings }
	if err := json.Unmarshal(report.Results, &results); err != nil {
		return nil, err
	}
	blockers := []blocker{}
	for _, source := range results {
		for _, entry := range source.Packages {
			pkg := entry.Package
			if len(entry.Vulnerabilities) > 0 && len(entry.Groups) == 0 {
				return nil, errors.New("OSV report has vulnerabilities without severity groups")
			}
			for _, group := range entry.Groups {
				score := 0.0
				if group.MaxSeverity != "" {
					var err error
					score, err = strconv.ParseFloat(group.MaxSeverity, 64)
					if err != nil {
						return nil, err
					}
				}
				fixable := false
				for _, vuln := range entry.Vulnerabilities {
					if !slices.Contains(group.IDs, vuln.ID) {
						continue
					}
					for _, affected := range vuln.Affected {
						if affected.Package.Ecosystem != pkg.Ecosystem ||
							affected.Package.normalizedName() != pkg.normalizedName() {
							continue
						}
						applies := slices.Contains(affected.Versions, pkg.Version)
						for _, r := range affected.Ranges {
							inRange, hasFix := r.evaluate(pkg)
							applies = applies || inRange
							fixable = fixable || hasFix
						}
						if !applies {
							continue
						}
						for _, severity := range affected.Severity {
							score = max(score, cvssScore(severity.Type, severity.Score))
						}
					}
				}
				if fixable && score >= 9 {
					blockers = append(blockers, blocker{pkg, score, group.IDs})
				}
			}
		}
	}
	return blockers, nil
}

func run() error {
	data, err := io.ReadAll(os.Stdin)
	if err != nil {
		return err
	}
	blockers, err := findBlockers(data)
	if err != nil {
		return err
	}
	return json.NewEncoder(os.Stdout).Encode(blockers)
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
