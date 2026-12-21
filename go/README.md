# cutout-qa (Go Module & Zero-Dependency CLI)

> **Disclosure:** Built alongside [remove-bg.cc](https://remove-bg.cc/?utm_source=pkggodev&utm_medium=readme&utm_campaign=cutout_qa_202612&utm_content=cutout-qa-go), an independent browser background remover (unrelated to remove.bg). This Go package and single-binary CLI use **zero external dependencies** (Go standard library `image/png` and `image/jpeg` only) and run 100% offline on any image pipeline.

`github.com/yixiao-lab/cutout-qa/go` brings the same pixel-level QA checks from our Python CLI (`pip install cutout-qa`) into Go services, CI containers, and backend image ingestion workers—catching off-white `#FFFFFF` border drift, under-filled (`< 85%`) Amazon main images, fake transparent PNGs, and shadowed passport/ID photo walls before marketplace or portal upload.

## Install

```bash
# Install the standalone CLI binary
go install github.com/yixiao-lab/cutout-qa/go/cmd/cutout-qa@latest

# Or import the library into your Go project
go get github.com/yixiao-lab/cutout-qa/go@latest
```

## CLI Quickstart

```bash
# Check Amazon pure-white (#FFFFFF) borders, 1600px zoom floor, and >=85% subject fill
cutout-qa amazon ./exports --tolerance 0 --json

# Catch fake transparent RGBA PNGs where 100% of pixels are opaque
cutout-qa alpha ./cutouts/

# Audit US white or regional light-blue (#BAE6FD) passport photo specs
cutout-qa passport ./id_photos --preset lightblue_id --bg lightblue
```

## Library Usage

```go
package main

import (
	"fmt"
	cutoutqa "github.com/yixiao-lab/cutout-qa/go"
)

func main() {
	res, err := cutoutqa.AuditAmazon("product_hero.png", cutoutqa.DefaultAmazonOptions())
	if err != nil {
		panic(err)
	}
	fmt.Printf("passed=%v white=%.2f%% fill=%.1f%%\n", res.Passed, res.BorderPureWhitePct, res.SubjectFillPct)
}
```

## Specifications Covered

| Command / Preset | Minimum Dimensions | Target Backdrop | Primary Pass Criteria |
|---|---|---|---|
| `amazon` | `1600 px` longest side (`1000 px` floor) | `#FFFFFF` (`255,255,255`) | Outer 4 px border `>= 99.5%` pure white; subject fill `>= 85%` |
| `alpha` | Any | True RGBA alpha | `transparent_pct >= 1.0%`; flags opaque `alpha=255` fake PNGs |
| `passport --preset us` | `600 × 600 px` (`1:1`) | `#FFFFFF` | `bg_std_dev <= 10.0`; `color_delta <= 18.0` |
| `passport --preset uk` | `600 × 750 px` (`4:5`) | `#E5E7EB` | Uniform plain light gray/cream backdrop |
| `passport --preset schengen` | `413 × 531 px` (`35:45`) | `#FFFFFF` | Shadow-free backdrop matching 35×45 mm @ 300 DPI |
| `passport --preset lightblue_id` | `600 × 600 px` | `#BAE6FD` | Uniform light blue backdrop for regional IDs/visas |

## Field Notes & Limitations

- **Standard library codecs only:** Decodes PNG and JPEG out of the box with zero CGo or external libraries. WebP inputs should be converted to PNG/JPEG first if running the Go binary.
- **No biometric face detection:** Like the Python edition, `AuditPassport` measures background color and shadow uniformity rather than eye position or eyeglass glare.
- **White clothing on `#FFFFFF`:** Subjects wearing white apparel touching the bottom frame edge can confuse simple non-white bounding-box fill estimates.

## Companion Online Workflow & Official References

If you need to generate clean pure-white product cutouts before auditing them in Go, try our [Amazon white background cutout workflow](https://remove-bg.cc/amazon-white-background?utm_source=pkggodev&utm_medium=readme&utm_campaign=cutout_qa_202612&utm_content=cutout-qa-go) (unlimited free watermark-free browser downloads up to 500 px; optional one-time Full HD packs from `$4.99`).

- [Go Standard Library `image/png` Package](https://pkg.go.dev/image/png)
- [Amazon Seller Central — Product Image Requirements (G1881)](https://sellercentral.amazon.com/help/hub/reference/external/G1881)
- [U.S. Department of State — Passport Photo Requirements](https://travel.state.gov/content/travel/en/passports/how-apply/photos.html)
