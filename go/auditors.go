// Package cutoutqa provides zero-dependency pixel-level image auditors for
// e-commerce pure-white (#FFFFFF) product cutouts, true transparent PNG alpha
// channels, and passport/visa photo backgrounds (white, light blue, and gray).
//
// Only the Go standard library (image, image/png, image/jpeg) is required.
package cutoutqa

import (
	"fmt"
	"image"
	"image/color"
	_ "image/jpeg"
	_ "image/png"
	"math"
	"os"
	"path/filepath"
	"sort"
	"strings"
)

// RGB represents an 8-bit sRGB color triplet.
type RGB struct {
	R uint8 `json:"r"`
	G uint8 `json:"g"`
	B uint8 `json:"b"`
}

// PassportPreset defines minimum pixel dimensions, aspect ratio, and default backdrop color.
type PassportPreset struct {
	Name      string
	Label     string
	MinWidth  int
	MinHeight int
	Aspect    float64 // 0 disables aspect check
	AspectTol float64
	DefaultBG string
}

// PassportBGColors maps preset background names to target sRGB colors.
var PassportBGColors = map[string]RGB{
	"white":     {R: 255, G: 255, B: 255},
	"lightblue": {R: 186, G: 230, B: 253}, // #BAE6FD
	"skyblue":   {R: 135, G: 206, B: 235}, // #87CEEB
	"gray":      {R: 229, G: 231, B: 235}, // #E5E7EB
}

// PassportPresets holds built-in passport/visa compliance rules.
var PassportPresets = map[string]PassportPreset{
	"us": {
		Name:      "us",
		Label:     "US Passport / DS-160 (2x2 in, 1:1)",
		MinWidth:  600,
		MinHeight: 600,
		Aspect:    1.0,
		AspectTol: 0.04,
		DefaultBG: "white",
	},
	"uk": {
		Name:      "uk",
		Label:     "UK Digital Passport (600x750+ px)",
		MinWidth:  600,
		MinHeight: 750,
		Aspect:    0.8,
		AspectTol: 0.06,
		DefaultBG: "gray",
	},
	"schengen": {
		Name:      "schengen",
		Label:     "Schengen / EU 35x45 mm (413x531+ px @ 300 DPI)",
		MinWidth:  413,
		MinHeight: 531,
		Aspect:    35.0 / 45.0,
		AspectTol: 0.05,
		DefaultBG: "white",
	},
	"lightblue_id": {
		Name:      "lightblue_id",
		Label:     "Light Blue ID / Visa (600x600+ px)",
		MinWidth:  600,
		MinHeight: 600,
		Aspect:    0,
		AspectTol: 0,
		DefaultBG: "lightblue",
	},
}

// AmazonOptions tunes pure-white border, zoom, and subject framing checks.
type AmazonOptions struct {
	WhiteTolerance int
	MinLongestSide int
	MinFillPct     float64
	BorderPx       int
}

// DefaultAmazonOptions returns Amazon Seller Central G1881 defaults.
func DefaultAmazonOptions() AmazonOptions {
	return AmazonOptions{
		WhiteTolerance: 0,
		MinLongestSide: 1600,
		MinFillPct:     85.0,
		BorderPx:       4,
	}
}

// AmazonResult contains the outcome of an Amazon main image audit.
type AmazonResult struct {
	Check              string   `json:"check"`
	File               string   `json:"file"`
	Dimensions         string   `json:"dimensions"`
	Format             string   `json:"format"`
	ZoomOK             bool     `json:"zoom_ok"`
	BorderPureWhitePct float64  `json:"border_pure_white_pct"`
	SubjectFillPct     float64  `json:"subject_fill_pct"`
	Passed             bool     `json:"passed"`
	Issues             []string `json:"issues"`
}

// AlphaResult reports whether a PNG carries real transparency vs a fake opaque RGBA canvas.
type AlphaResult struct {
	Check                  string   `json:"check"`
	File                   string   `json:"file"`
	Dimensions             string   `json:"dimensions"`
	Format                 string   `json:"format"`
	TransparentPct         float64  `json:"transparent_pct"`
	SemiTransparentEdgePct float64  `json:"semi_transparent_edge_pct"`
	Passed                 bool     `json:"passed"`
	Issues                 []string `json:"issues"`
}

// PassportOptions tunes passport/visa photo verification checks.
type PassportOptions struct {
	Preset        string
	BG            string
	MaxStdDev     float64
	MaxColorDelta float64
}

// DefaultPassportOptions returns US white-background passport defaults.
func DefaultPassportOptions() PassportOptions {
	return PassportOptions{
		Preset:        "us",
		BG:            "",
		MaxStdDev:     10.0,
		MaxColorDelta: 18.0,
	}
}

// PassportResult contains the outcome of a passport/ID photo audit.
type PassportResult struct {
	Check      string     `json:"check"`
	Preset     string     `json:"preset"`
	TargetBG   string     `json:"target_bg"`
	File       string     `json:"file"`
	Dimensions string     `json:"dimensions"`
	BGMeanRGB  [3]float64 `json:"bg_mean_rgb"`
	BGStdDev   float64    `json:"bg_std_dev"`
	ColorDelta float64    `json:"color_delta"`
	Passed     bool       `json:"passed"`
	Issues     []string   `json:"issues"`
}

// CollectImagePaths returns supported PNG/JPEG paths from a single file or directory.
func CollectImagePaths(target string) ([]string, error) {
	info, err := os.Stat(target)
	if err != nil {
		return nil, err
	}
	if !info.IsDir() {
		return []string{target}, nil
	}
	entries, err := os.ReadDir(target)
	if err != nil {
		return nil, err
	}
	var out []string
	for _, e := range entries {
		if e.IsDir() {
			continue
		}
		ext := strings.ToLower(filepath.Ext(e.Name()))
		if ext == ".png" || ext == ".jpg" || ext == ".jpeg" {
			out = append(out, filepath.Join(target, e.Name()))
		}
	}
	sort.Strings(out)
	return out, nil
}

func decodeImageFile(path string) (image.Image, string, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, "", err
	}
	defer f.Close()
	return image.Decode(f)
}

// flattenPixel composites an image pixel over pure white (255, 255, 255).
func flattenPixel(c color.Color) (uint8, uint8, uint8) {
	n := color.NRGBAModel.Convert(c).(color.NRGBA)
	if n.A == 255 {
		return n.R, n.G, n.B
	}
	if n.A == 0 {
		return 255, 255, 255
	}
	a := float64(n.A) / 255.0
	inv := 1.0 - a
	r := uint8(math.Round(float64(n.R)*a + 255.0*inv))
	g := uint8(math.Round(float64(n.G)*a + 255.0*inv))
	b := uint8(math.Round(float64(n.B)*a + 255.0*inv))
	return r, g, b
}

func roundTo(val float64, places int) float64 {
	p := math.Pow(10, float64(places))
	return math.Round(val*p) / p
}

// AuditAmazon checks an image against Amazon pure-white (#FFFFFF), zoom resolution, and 85% framing rules.
func AuditAmazon(path string, opts AmazonOptions) (AmazonResult, error) {
	im, format, err := decodeImageFile(path)
	if err != nil {
		return AmazonResult{}, err
	}
	if opts.MinLongestSide <= 0 {
		opts.MinLongestSide = 1600
	}
	if opts.MinFillPct <= 0 {
		opts.MinFillPct = 85.0
	}
	if opts.BorderPx <= 0 {
		opts.BorderPx = 4
	}

	b := im.Bounds()
	w, h := b.Dx(), b.Dy()
	ring := opts.BorderPx
	if w/4 < ring {
		ring = w / 4
	}
	if h/4 < ring {
		ring = h / 4
	}
	if ring < 1 {
		ring = 1
	}

	threshold := 255 - opts.WhiteTolerance
	if threshold < 0 {
		threshold = 0
	}

	var borderTotal, borderWhite int
	minX, minY := w, h
	maxX, maxY := -1, -1

	for y := 0; y < h; y++ {
		for x := 0; x < w; x++ {
			r, g, bl := flattenPixel(im.At(b.Min.X+x, b.Min.Y+y))
			onBorder := y < ring || y >= h-ring || x < ring || x >= w-ring
			if onBorder {
				borderTotal++
				if int(r) >= threshold && int(g) >= threshold && int(bl) >= threshold {
					borderWhite++
				}
			}
			if r < 250 || g < 250 || bl < 250 {
				if x < minX {
					minX = x
				}
				if x > maxX {
					maxX = x
				}
				if y < minY {
					minY = y
				}
				if y > maxY {
					maxY = y
				}
			}
		}
	}

	borderPct := roundTo(float64(borderWhite)/float64(maxInt(1, borderTotal))*100.0, 2)
	fillPct := 0.0
	if maxX >= minX && maxY >= minY {
		bw := float64(maxX-minX+1) / float64(w)
		bh := float64(maxY-minY+1) / float64(h)
		if bh > bw {
			bw = bh
		}
		fillPct = roundTo(bw*100.0, 1)
	}

	longest := w
	if h > longest {
		longest = h
	}
	zoomOK := longest >= opts.MinLongestSide

	issues := make([]string, 0)
	if longest < 1000 {
		issues = append(issues, fmt.Sprintf("Longest side %dpx is below Amazon 1000px floor.", longest))
	} else if !zoomOK {
		issues = append(issues, fmt.Sprintf("Longest side %dpx is below %dpx zoom target.", longest, opts.MinLongestSide))
	}
	if borderPct < 99.5 {
		issues = append(issues, fmt.Sprintf("Border pure-white ratio is %.2f%% (expected >= 99.5%% at tol=%d).", borderPct, opts.WhiteTolerance))
	}
	if fillPct < opts.MinFillPct {
		issues = append(issues, fmt.Sprintf("Subject fills %.1f%% of frame (Amazon target >= %.1f%%).", fillPct, opts.MinFillPct))
	}

	return AmazonResult{
		Check:              "amazon",
		File:               filepath.Base(path),
		Dimensions:         fmt.Sprintf("%dx%d", w, h),
		Format:             format,
		ZoomOK:             zoomOK,
		BorderPureWhitePct: borderPct,
		SubjectFillPct:     fillPct,
		Passed:             len(issues) == 0,
		Issues:             issues,
	}, nil
}

// AuditAlpha inspects alpha channel pixels to detect fake transparent PNGs and feathered edge ratios.
func AuditAlpha(path string) (AlphaResult, error) {
	im, format, err := decodeImageFile(path)
	if err != nil {
		return AlphaResult{}, err
	}
	b := im.Bounds()
	w, h := b.Dx(), b.Dy()
	total := maxInt(1, w*h)

	var anyTransparent, semiTransparent int
	for y := b.Min.Y; y < b.Max.Y; y++ {
		for x := b.Min.X; x < b.Max.X; x++ {
			n := color.NRGBAModel.Convert(im.At(x, y)).(color.NRGBA)
			if n.A < 255 {
				anyTransparent++
				if n.A > 0 {
					semiTransparent++
				}
			}
		}
	}

	transparentPct := roundTo(float64(anyTransparent)/float64(total)*100.0, 2)
	semiPct := roundTo(float64(semiTransparent)/float64(total)*100.0, 2)

	issues := make([]string, 0)
	if anyTransparent == 0 {
		issues = append(issues, "No transparent pixels found (100% of pixels are opaque alpha=255).")
	} else if transparentPct < 1.0 {
		issues = append(issues, fmt.Sprintf("Only %.2f%% transparent pixels found; background may still be baked in.", transparentPct))
	}

	return AlphaResult{
		Check:                  "alpha",
		File:                   filepath.Base(path),
		Dimensions:             fmt.Sprintf("%dx%d", w, h),
		Format:                 format,
		TransparentPct:         transparentPct,
		SemiTransparentEdgePct: semiPct,
		Passed:                 len(issues) == 0,
		Issues:                 issues,
	}, nil
}

// AuditPassport checks passport/visa pixel minimums, aspect ratio, backdrop uniformity, and RGB color delta.
func AuditPassport(path string, opts PassportOptions) (PassportResult, error) {
	if opts.Preset == "" {
		opts.Preset = "us"
	}
	spec, ok := PassportPresets[opts.Preset]
	if !ok {
		return PassportResult{}, fmt.Errorf("unknown preset %q", opts.Preset)
	}
	bgName := opts.BG
	if bgName == "" {
		bgName = spec.DefaultBG
	}
	targetRGB, ok := PassportBGColors[bgName]
	if !ok {
		return PassportResult{}, fmt.Errorf("unknown background %q", bgName)
	}
	if opts.MaxStdDev <= 0 {
		opts.MaxStdDev = 10.0
	}
	if opts.MaxColorDelta <= 0 {
		opts.MaxColorDelta = 18.0
	}

	im, _, err := decodeImageFile(path)
	if err != nil {
		return PassportResult{}, err
	}
	b := im.Bounds()
	w, h := b.Dx(), b.Dy()

	topH := maxInt(1, int(float64(h)*0.12))
	sideH := maxInt(topH, int(float64(h)*0.45))
	sideW := maxInt(1, int(float64(w)*0.12))

	samples := make([][3]float64, 0, topH*w+2*(sideH-topH)*sideW)
	for y := 0; y < topH; y++ {
		for x := 0; x < w; x++ {
			r, g, bl := flattenPixel(im.At(b.Min.X+x, b.Min.Y+y))
			samples = append(samples, [3]float64{float64(r), float64(g), float64(bl)})
		}
	}
	for y := topH; y < sideH; y++ {
		for x := 0; x < sideW; x++ {
			r, g, bl := flattenPixel(im.At(b.Min.X+x, b.Min.Y+y))
			samples = append(samples, [3]float64{float64(r), float64(g), float64(bl)})
		}
		for x := w - sideW; x < w; x++ {
			r, g, bl := flattenPixel(im.At(b.Min.X+x, b.Min.Y+y))
			samples = append(samples, [3]float64{float64(r), float64(g), float64(bl)})
		}
	}

	n := float64(maxInt(1, len(samples)))
	var sumR, sumG, sumB float64
	for _, s := range samples {
		sumR += s[0]
		sumG += s[1]
		sumB += s[2]
	}
	meanR, meanG, meanB := sumR/n, sumG/n, sumB/n

	var varR, varG, varB float64
	for _, s := range samples {
		varR += (s[0] - meanR) * (s[0] - meanR)
		varG += (s[1] - meanG) * (s[1] - meanG)
		varB += (s[2] - meanB) * (s[2] - meanB)
	}
	stdDev := roundTo((math.Sqrt(varR/n)+math.Sqrt(varG/n)+math.Sqrt(varB/n))/3.0, 2)
	delta := roundTo(math.Sqrt(
		(meanR-float64(targetRGB.R))*(meanR-float64(targetRGB.R))+
			(meanG-float64(targetRGB.G))*(meanG-float64(targetRGB.G))+
			(meanB-float64(targetRGB.B))*(meanB-float64(targetRGB.B)),
	), 1)

	issues := make([]string, 0)
	if w < spec.MinWidth || h < spec.MinHeight {
		issues = append(issues, fmt.Sprintf("Dimensions %dx%d below %s minimum %dx%d.", w, h, spec.Name, spec.MinWidth, spec.MinHeight))
	}
	if spec.Aspect > 0 {
		actual := float64(w) / float64(maxInt(1, h))
		if math.Abs(actual-spec.Aspect) > spec.AspectTol {
			issues = append(issues, fmt.Sprintf("Aspect ratio %.3f does not match %s spec (%.3f).", actual, spec.Name, spec.Aspect))
		}
	}
	if stdDev > opts.MaxStdDev {
		issues = append(issues, fmt.Sprintf("Background shadow variance too high (std_dev=%.2f > %.1f).", stdDev, opts.MaxStdDev))
	}
	if delta > opts.MaxColorDelta {
		issues = append(issues, fmt.Sprintf("Background RGB(%.1f, %.1f, %.1f) deviates from %s by %.1f (max %.1f).", meanR, meanG, meanB, bgName, delta, opts.MaxColorDelta))
	}

	return PassportResult{
		Check:      "passport",
		Preset:     spec.Name,
		TargetBG:   bgName,
		File:       filepath.Base(path),
		Dimensions: fmt.Sprintf("%dx%d", w, h),
		BGMeanRGB:  [3]float64{roundTo(meanR, 1), roundTo(meanG, 1), roundTo(meanB, 1)},
		BGStdDev:   stdDev,
		ColorDelta: delta,
		Passed:     len(issues) == 0,
		Issues:     issues,
	}, nil
}

func maxInt(a, b int) int {
	if a > b {
		return a
	}
	return b
}
