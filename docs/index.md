# cutout-qa Documentation

> **Disclosure:** Built alongside [remove-bg.cc](https://remove-bg.cc/?utm_source=readthedocs&utm_medium=docs&utm_campaign=cutout_qa_202612&utm_content=rtd-overview), an independent online background remover (unrelated to remove.bg). Every CLI, library, and GitHub Action documented here runs 100% offline on your own images.

`cutout-qa` is a lightweight multi-language quality-assurance toolkit (Python on PyPI, Go on `pkg.go.dev`, Rust on `crates.io`, and a composite GitHub Action) that catches pixel-level image defects before they trigger automated rejections on Amazon Seller Central, Shopify storefronts, print kiosks, and government passport/visa portals.

## Quick Install

=== "Python (PyPI)"

    ```bash
    pip install cutout-qa
    cutout-qa amazon ./exports --tolerance 0
    ```

=== "Go (`pkg.go.dev`)"

    ```bash
    go install github.com/yixiao-lab/cutout-qa/go/cmd/cutout-qa@latest
    cutout-qa amazon ./exports --tolerance 0
    ```

=== "Rust (`crates.io`)"

    ```bash
    cargo install cutout-qa
    cutout-qa amazon ./exports
    ```

## What It Audits

| Check | Primary Defects Caught | Exit Code on Failure |
|---|---|---|
| `amazon` | Off-white `#FFFFFF` border drift (`RGB 250–253`), `< 1600 px` zoom floor, `< 85%` subject framing, CMYK uploads | `1` |
| `alpha` | Fake transparent PNGs (`RGBA` where 100% of pixels are `alpha=255`), overly hard/unfeathered edges | `1` |
| `passport` | Shadowed home walls (`bg_std_dev > 10`), off-spec white or light-blue (`#BAE6FD`) backdrops, `< 600 px` portal floor | `1` |
| `stamp-dpi` | Missing `300 DPI` print metadata header (stamps losslessly without resizing) | `0` |

## Official Technical References

- [Amazon Seller Central — Product Image Requirements (G1881)](https://sellercentral.amazon.com/help/hub/reference/external/G1881)
- [U.S. Department of State — Passport Photo Requirements](https://travel.state.gov/content/travel/en/passports/how-apply/photos.html)
- [GOV.UK — Rules for Digital Passport Photos](https://www.gov.uk/photos-for-passports)
- [W3C Portable Network Graphics (PNG) Specification (Third Edition)](https://www.w3.org/TR/png-3/)
