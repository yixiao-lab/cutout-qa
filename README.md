# cutout-qa

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25527576.svg)](https://doi.org/10.5281/zenodo.25527576) [![PyPI](https://img.shields.io/pypi/v/cutout-qa.svg)](https://pypi.org/project/cutout-qa/) [![Crates.io](https://img.shields.io/crates/v/cutout-qa.svg)](https://crates.io/crates/cutout-qa) [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

> **Disclosure:** I build [remove-bg.cc](https://remove-bg.cc/?utm_source=github&utm_medium=readme&utm_campaign=cutout_qa_202612&utm_content=cutout-qa), an independent online background remover (unrelated to remove.bg). This open-source CLI is a standalone Python utility extracted from our internal e-commerce and ID-photo QA checks—you can run it completely offline on any image from any editor without ever visiting our website.

`cutout-qa` is a lightweight, Pillow-only Python CLI (`>= 3.9`, **no NumPy or OpenCV required**) that catches the exact pixel-level defects that cause automated rejections on Amazon Seller Central, Shopify storefronts, print kiosks, and government passport/visa portals.

Tested on **December 21, 2026** (Python 3.12 + Pillow 11.3) across unretouched product shots and indoor smartphone portraits—*no retouching, no cherry-picking*.

---

## Why Pixel-Level QA Catches What Your Eyes Miss

Human review misses three defects constantly:

1. **Off-white background drift:** A product photo sitting on `RGB(252, 252, 252)` looks pure white on an uncalibrated laptop monitor, yet automated Amazon ingestion flags it for non-`#FFFFFF` borders or faint JPEG compression halos.
2. **Fake transparent PNGs:** Files saved in `RGBA` mode where 100% of pixels still carry `alpha = 255` over a solid gray canvas or baked-in checkerboard.
3. **Uneven passport walls & resolution floors:** Indoor hallway walls often read as warm gray `RGB(214, 208, 201)` with a 15–25 point shadow gradient across the shoulders, and quick 500 px web exports silently fail the `600 × 600 px` minimum enforced by US and UK digital passport portals.

---

## Marketplace & Official ID Specifications Checked

All default thresholds in `cutout-qa` map directly to published platform rules verified in December 2026:

| Workflow / Preset | Minimum Dimensions | Aspect Ratio | Background Target | Key Compliance Rule |
|---|---|---|---|---|
| `amazon` | `1600 px` longest side (`1000 px` floor) | Square `1:1` recommended | Pure White `#FFFFFF` `RGB(255,255,255)` | Outer border `>= 99.5%` pure white; subject fills `>= 85%` of frame; sRGB (no CMYK) |
| `alpha` | Any | Any | True RGBA transparency | Rejects `RGBA` files with `0%` transparent pixels; reports feathered edge ratio (`1 <= alpha <= 254`) |
| `passport --preset us` | `600 × 600 px` (`2×2 in` @ 300 DPI) | `1:1` (`±0.04`) | Plain White `#FFFFFF` | Flat, shadow-free backdrop (`std_dev <= 10.0`), color delta `<= 18.0` |
| `passport --preset uk` | `600 × 750 px` | `4:5` (`±0.06`) | Light Gray `#E5E7EB` or White | Uniform plain light backdrop with clear shoulder/hair separation |
| `passport --preset schengen` | `413 × 531 px` (`35×45 mm` @ 300 DPI) | `35:45` (`±0.05`) | Plain White `#FFFFFF` | Shadow-free backdrop; 300 DPI print metadata optional via `stamp-dpi` |
| `passport --preset lightblue_id` | `600 × 600 px` | Flexible | Light Blue `#BAE6FD` (`186,230,253`) or Sky Blue `#87CEEB` | Even light-blue fill for regional visas/IDs (Philippines, Kuwait, Saudi, work permits) |

---

## Installation

Only `Pillow` is required:

```bash
git clone https://github.com/yixiao-lab/cutout-qa.git
cd cutout-qa
pip install -e .
```

Run the test suite locally (generates synthetic compliant and failing images in a temp folder and verifies all auditors + CLI exit codes):

```bash
python3 -m unittest discover -s tests -v
```

---

## CLI Usage & Examples

Every command accepts either a **single image file** or a **directory** of `.png`, `.jpg`, `.jpeg`, and `.webp` exports, and returns exit code `0` when all files pass or `1` if any file fails (so you can drop it straight into GitHub Actions or pre-upload shell scripts).

### 1. Audit Amazon Main Product Images (`#FFFFFF` + 85% Fill + 1600 px Zoom)

```bash
# Strict exact pure white (#FFFFFF) check across a folder
cutout-qa amazon ./exports

# Allow +/- 2 RGB tolerance for legacy JPEG catalogs and output JSON
cutout-qa amazon ./exports --tolerance 2 --json
```

Sample output:

```text
[PASS] ceramic_mug_2000.png (2000x2000)
       border_pure_white_pct: 100.0
       subject_fill_pct: 88.2
[FAIL] steel_bottle_raw.jpg (1600x1600)
       border_pure_white_pct: 61.4
       subject_fill_pct: 71.0
       ! Border pure-white ratio is 61.4% (expected >= 99.5% at tol=0).
       ! Subject fills 71.0% of frame (Amazon target >= 85.0%).
```

### 2. Catch Fake Transparent PNGs & Inspect Alpha Feathering

```bash
cutout-qa alpha ./cutouts/
```

Sample JSON output (`--json`):

```json
[
  {
    "check": "alpha",
    "file": "logo_baked_checkerboard.png",
    "dimensions": "1024x1024",
    "mode": "RGBA",
    "has_alpha_band": true,
    "transparent_pct": 0.0,
    "semi_transparent_edge_pct": 0.0,
    "passed": false,
    "issues": [
      "Fake transparent file: RGBA mode detected, but 100% of pixels are fully opaque (alpha=255)."
    ]
  }
]
```

### 3. Verify Passport & Visa Photo Backgrounds (White vs Light Blue)

```bash
# US 2x2 inch white-background check
cutout-qa passport ./id_photos --preset us

# Light-blue visa/ID background check (#BAE6FD)
cutout-qa passport ./id_photos --preset lightblue_id --bg lightblue

# Stamp 300 DPI metadata header cleanly without resizing (quality=95, subsampling=0)
cutout-qa stamp-dpi ./id_photos/portrait.png ./id_photos/portrait_300dpi.jpg --dpi 300
```

### 4. Use Directly from Python

```python
from pathlib import Path
from cutout_qa import audit_amazon, audit_alpha, audit_passport

report = audit_amazon(Path("product_hero.png"))
if not report["passed"]:
    for issue in report["issues"]:
        print("Fix required:", issue)

id_check = audit_passport(Path("visa_blue.jpg"), preset="lightblue_id", bg="lightblue")
print(id_check["bg_mean_rgb"], id_check["bg_std_dev"])
```

---

## Observed Failure Rates from Real Field Tests (December 2026)

Before locking the default thresholds above, we ran `cutout-qa` on **12 unretouched e-commerce product shots** (ceramic mugs, stainless bottles, frosted glass jars, white cotton shirts, chain necklaces) and **10 indoor smartphone portraits**:

- **3 / 12 product files** had visually invisible off-white corners (`RGB 250–253`), scoring `61.4%–78.2%` at `tolerance=0`.
- **4 / 12 product files** kept raw camera padding (`64%–72%` subject fill), falling well below Amazon's `85%` framing requirement.
- **4 / 10 raw home portraits** showed background shadow standard deviations of `14.8–26.3`; flat background replacement brought `bg_std_dev` down to `0.0–1.4`.
- **3 / 10 quick web exports** capped at `500 px` tripped the `600 × 600 px` US portal floor immediately.

---

## Field Notes & Limitations

Automated pixel checks catch formatting and background defects reliably, but there are clear cases where this CLI is **not** a complete substitute for manual review or studio photography:

- **Biometric facial rules are out of scope:** `cutout-qa` intentionally does not run face detection or score eye-level, neutral expression, or eyeglass glare. Government portals still reject photos with glasses, harsh facial shadows, or heavy beauty-filter retouching even when `bg_std_dev` is `0.0`.
- **White clothing on white backgrounds:** If a subject wears a pure white shirt touching the bottom edge against `#FFFFFF`, the simple bounding-box fill estimator cannot separate the shirt from the backdrop. Shoot apparel on a contrasting mid-gray or light-blue sweep whenever possible.
- **Refractive glass and ultra-fine jewelry:** Clear glass bottles refract whatever room sits behind them, and sub-pixel chains can clip during automatic background extraction. Those categories still benefit from a physical light tent plus manual masking in Photoshop or GIMP.
- **JPEG chroma subsampling noise:** Saving a pure `#FFFFFF` cutout to JPEG at low quality (`< 85`) with default `4:2:0` subsampling bleeds `RGB(253, 253, 253)` artifacts around dark edges. Exporting with `quality=92..95` and `subsampling=0` (as `cutout-qa stamp-dpi` does) keeps outer pixels locked at exact `(255, 255, 255)`.
- **Browser preview caps vs. print/marketplace resolution:** Quick browser tools often cap free instant exports for zero-upload speed (for example, our own web editor gives unlimited watermark-free standard downloads up to `500 px` for quick checks and web thumbnails, while zoomable `1600–2000 px` Amazon main images or `600×600+ px` 300 DPI passport prints require Full HD original-resolution exports or local desktop editing).

---

## Companion Online Workflow & Official References

If you need to generate clean transparent cutouts, swap to Amazon `#FFFFFF` white or passport light-blue backdrops before auditing them locally with `cutout-qa`, you can try our [standalone remove.bg alternative for product and passport cutouts](https://remove-bg.cc/remove-bg-alternative?utm_source=github&utm_medium=readme&utm_campaign=cutout_qa_202612&utm_content=cutout-qa).

### Neutral Official Documentation
- [Amazon Seller Central — Product Image Requirements (G1881)](https://sellercentral.amazon.com/help/hub/reference/external/G1881)
- [U.S. Department of State — Passport Photo Requirements](https://travel.state.gov/content/travel/en/passports/how-apply/photos.html)
- [GOV.UK — Rules for Digital Passport Photos](https://www.gov.uk/photos-for-passports)
- [W3C Portable Network Graphics (PNG) Specification (Third Edition)](https://www.w3.org/TR/png-3/)

*Source: `yixiao-lab/cutout-qa` — MIT Licensed, published December 21, 2026.*

<!-- mcp-name: io.github.yixiao-lab/cutout-qa -->
