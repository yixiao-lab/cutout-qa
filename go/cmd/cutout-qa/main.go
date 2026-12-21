// Command cutout-qa audits Amazon #FFFFFF product cutouts, transparent PNG
// alpha channels, and passport/visa photo backgrounds using Go's standard library.
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"os"

	cutoutqa "github.com/yixiao-lab/cutout-qa/go"
)

func usage() {
	fmt.Fprintf(os.Stderr, `cutout-qa (Go) — Zero-dependency e-commerce, PNG alpha & passport photo auditor

Usage:
  cutout-qa amazon   [--tolerance 0] [--min-side 1600] [--min-fill 85] [--json] <file-or-dir>
  cutout-qa alpha    [--json] <file-or-dir>
  cutout-qa passport [--preset us|uk|schengen|lightblue_id] [--bg white|lightblue|skyblue|gray] [--json] <file-or-dir>
`)
}

func main() {
	if len(os.Args) < 2 {
		usage()
		os.Exit(2)
	}
	sub := os.Args[1]
	switch sub {
	case "amazon":
		fs := flag.NewFlagSet("amazon", flag.ExitOnError)
		tol := fs.Int("tolerance", 0, "RGB white tolerance (default 0 for exact #FFFFFF)")
		minSide := fs.Int("min-side", 1600, "Minimum longest side in px")
		minFill := fs.Float64("min-fill", 85.0, "Minimum subject fill percentage")
		asJSON := fs.Bool("json", false, "Output JSON")
		_ = fs.Parse(os.Args[2:])
		if fs.NArg() < 1 {
			usage()
			os.Exit(2)
		}
		files, err := cutoutqa.CollectImagePaths(fs.Arg(0))
		must(err)
		opts := cutoutqa.DefaultAmazonOptions()
		opts.WhiteTolerance = *tol
		opts.MinLongestSide = *minSide
		opts.MinFillPct = *minFill
		results := make([]cutoutqa.AmazonResult, 0, len(files))
		allPass := true
		for _, f := range files {
			r, err := cutoutqa.AuditAmazon(f, opts)
			must(err)
			if !r.Passed {
				allPass = false
			}
			results = append(results, r)
		}
		outputAmazon(results, *asJSON)
		if !allPass {
			os.Exit(1)
		}

	case "alpha":
		fs := flag.NewFlagSet("alpha", flag.ExitOnError)
		asJSON := fs.Bool("json", false, "Output JSON")
		_ = fs.Parse(os.Args[2:])
		if fs.NArg() < 1 {
			usage()
			os.Exit(2)
		}
		files, err := cutoutqa.CollectImagePaths(fs.Arg(0))
		must(err)
		results := make([]cutoutqa.AlphaResult, 0, len(files))
		allPass := true
		for _, f := range files {
			r, err := cutoutqa.AuditAlpha(f)
			must(err)
			if !r.Passed {
				allPass = false
			}
			results = append(results, r)
		}
		outputAlpha(results, *asJSON)
		if !allPass {
			os.Exit(1)
		}

	case "passport":
		fs := flag.NewFlagSet("passport", flag.ExitOnError)
		preset := fs.String("preset", "us", "Preset: us, uk, schengen, lightblue_id")
		bg := fs.String("bg", "", "Override background: white, lightblue, skyblue, gray")
		asJSON := fs.Bool("json", false, "Output JSON")
		_ = fs.Parse(os.Args[2:])
		if fs.NArg() < 1 {
			usage()
			os.Exit(2)
		}
		files, err := cutoutqa.CollectImagePaths(fs.Arg(0))
		must(err)
		opts := cutoutqa.DefaultPassportOptions()
		opts.Preset = *preset
		opts.BG = *bg
		results := make([]cutoutqa.PassportResult, 0, len(files))
		allPass := true
		for _, f := range files {
			r, err := cutoutqa.AuditPassport(f, opts)
			must(err)
			if !r.Passed {
				allPass = false
			}
			results = append(results, r)
		}
		outputPassport(results, *asJSON)
		if !allPass {
			os.Exit(1)
		}

	default:
		usage()
		os.Exit(2)
	}
}

func must(err error) {
	if err != nil {
		fmt.Fprintln(os.Stderr, "error:", err)
		os.Exit(2)
	}
}

func outputAmazon(rows []cutoutqa.AmazonResult, asJSON bool) {
	if asJSON {
		b, _ := json.MarshalIndent(rows, "", "  ")
		fmt.Println(string(b))
		return
	}
	for _, r := range rows {
		st := "PASS"
		if !r.Passed {
			st = "FAIL"
		}
		fmt.Printf("[%s] %s (%s) white=%.2f%% fill=%.1f%%\n", st, r.File, r.Dimensions, r.BorderPureWhitePct, r.SubjectFillPct)
		for _, issue := range r.Issues {
			fmt.Printf("       ! %s\n", issue)
		}
	}
}

func outputAlpha(rows []cutoutqa.AlphaResult, asJSON bool) {
	if asJSON {
		b, _ := json.MarshalIndent(rows, "", "  ")
		fmt.Println(string(b))
		return
	}
	for _, r := range rows {
		st := "PASS"
		if !r.Passed {
			st = "FAIL"
		}
		fmt.Printf("[%s] %s (%s) transparent=%.2f%% semi_edge=%.2f%%\n", st, r.File, r.Dimensions, r.TransparentPct, r.SemiTransparentEdgePct)
		for _, issue := range r.Issues {
			fmt.Printf("       ! %s\n", issue)
		}
	}
}

func outputPassport(rows []cutoutqa.PassportResult, asJSON bool) {
	if asJSON {
		b, _ := json.MarshalIndent(rows, "", "  ")
		fmt.Println(string(b))
		return
	}
	for _, r := range rows {
		st := "PASS"
		if !r.Passed {
			st = "FAIL"
		}
		fmt.Printf("[%s] %s (%s) bg=%v std=%.2f delta=%.1f\n", st, r.File, r.Dimensions, r.BGMeanRGB, r.BGStdDev, r.ColorDelta)
		for _, issue := range r.Issues {
			fmt.Printf("       ! %s\n", issue)
		}
	}
}
