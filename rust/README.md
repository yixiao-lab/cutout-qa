# cutout-qa (Rust Crate & CLI)

> **Disclosure:** Built alongside [remove-bg.cc](https://remove-bg.cc/?utm_source=cratesio&utm_medium=readme&utm_campaign=cutout_qa_202612&utm_content=cutout-qa-rust), an independent online background remover (unrelated to remove.bg). This pure-Rust crate and CLI run 100% offline with zero C/FFI dependencies.

`cutout-qa` audits PNG and JPEG images against automated marketplace and government ID rules before upload:

- **Amazon Main Image (`#FFFFFF` + `1600 px` zoom + `85%` framing):** Catches off-white `RGB(252,252,252)` border creep and under-filled product cutouts.
- **Transparent PNG Alpha Audit:** Detects fake transparent `RGBA` PNGs where 100% of pixels are opaque (`alpha = 255`) and measures feathered edge ratios.
- **Passport & Visa Photo Audit:** Validates `us` (`600×600`), `uk` (`600×750`), `schengen` (`413×531`), and `lightblue_id` (`#BAE6FD`) dimensions, backdrop shadow uniformity (`std_dev <= 10.0`), and RGB delta.

## Install

```bash
cargo install cutout-qa
```

Or add to your `Cargo.toml`:

```toml
[dependencies]
cutout-qa = "0.1"
```

## CLI Usage

```bash
# Audit Amazon pure-white (#FFFFFF) borders, zoom floor, and >=85% subject fill
cutout-qa amazon ./exports --tolerance 0

# Detect fake transparent PNGs and measure feathered alpha pixels
cutout-qa alpha ./cutouts

# Verify US white or regional light-blue (#BAE6FD) passport photo specs
cutout-qa passport ./id-photos --preset lightblue_id --bg lightblue
```

## Library Example

```rust,no_run
use std::path::Path;
use cutout_qa::{audit_amazon, AmazonOptions};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let report = audit_amazon(Path::new("hero_mug.png"), &AmazonOptions::default())?;
    println!(
        "passed={} white={:.2}% fill={:.1}%",
        report.passed, report.border_pure_white_pct, report.subject_fill_pct
    );
    Ok(())
}
```

## Field Notes & Limitations

- Supports PNG and JPEG via pure-Rust decoders (no system `libpng`/`libjpeg` required).
- Does not score biometric facial alignment, expression, or eyeglass glare on passport photos.
- White apparel touching the bottom frame edge against `#FFFFFF` can under-report bounding-box fill.

## Companion Online Workflow & Official References

Need clean pure-white product cutouts or light-blue passport backgrounds before running `cutout-qa`? Try our [Amazon white background cutout workflow](https://remove-bg.cc/amazon-white-background?utm_source=cratesio&utm_medium=readme&utm_campaign=cutout_qa_202612&utm_content=cutout-qa-rust) (unlimited free browser downloads up to 500 px; optional one-time Full HD packs from `$4.99`).

- [Amazon Seller Central — Product Image Requirements (G1881)](https://sellercentral.amazon.com/help/hub/reference/external/G1881)
- [U.S. Department of State — Passport Photo Requirements](https://travel.state.gov/content/travel/en/passports/how-apply/photos.html)
- [W3C Portable Network Graphics (PNG) Specification (Third Edition)](https://www.w3.org/TR/png-3/)
