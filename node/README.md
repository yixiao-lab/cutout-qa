# cutout-qa (Node.js — Zero Dependencies)

> **Disclosure:** Built alongside [remove-bg.cc](https://remove-bg.cc/?utm_source=npm&utm_medium=readme&utm_campaign=cutout_qa_202612&utm_content=cutout-qa-npm), an independent browser background remover (unrelated to remove.bg). This npm package has **zero runtime dependencies** (built purely on Node's built-in `node:zlib` PNG decoder) and runs 100% offline in CI, Shopify/Next.js asset pipelines, or local folders.

`cutout-qa` catches the exact pixel-level defects that slip past visual preview and cause rejections on Amazon Seller Central, storefront grids, and digital passport portals:

- **Off-white border drift** (`RGB 252,252,252` looks pure white on laptop screens, yet fails exact `#FFFFFF` ingestion checks).
- **Under-filled product framing** (raw cutouts with `< 85%` subject fill look tiny in search results and trigger Amazon suppression).
- **Fake transparent PNGs** (`RGBA` files where 100% of pixels still have `alpha = 255` over a baked checkerboard or solid background).
- **Uneven passport/ID backdrops** (indoor wall shadow gradients with `bgStdDev > 10` or off-spec white / light-blue fills).

---

## Install & Run

Requires Node.js `>= 18`. Zero native bindings, zero C++ build steps:

```bash
# Run instantly without installing globally
npx cutout-qa amazon ./exports --tolerance 0

# Or install in your project / CI
npm install -D cutout-qa
```

### CLI Examples

```bash
# 1. Audit Amazon main product PNGs (#FFFFFF border, >=1600px zoom, >=85% fill)
cutout-qa amazon ./product-pngs --tolerance 0 --json

# 2. Catch fake transparent PNGs and measure feathered alpha edge ratio
cutout-qa alpha ./cutouts

# 3. Verify US white or regional light-blue (#BAE6FD) passport photo specs
cutout-qa passport ./id-photos --preset lightblue_id --bg lightblue
```

Exit code is `0` when every file passes and `1` if any image fails—ready for pre-commit hooks or GitHub Actions.

### Programmatic API (ESM)

```js
import { auditAmazonPng, auditAlphaPng, auditPassportPng } from 'cutout-qa';

const amazon = auditAmazonPng('./hero-mug.png', { whiteTolerance: 0 });
if (!amazon.passed) {
  console.error(amazon.issues);
}

const alpha = auditAlphaPng('./logo-cutout.png');
console.log(alpha.transparentPct, alpha.semiTransparentEdgePct);

const idCheck = auditPassportPng('./visa-photo.png', { preset: 'lightblue_id' });
console.log(idCheck.bgMeanRgb, idCheck.bgStdDev, idCheck.colorDelta);
```

---

## Specifications Verified

| Command / Preset | Minimum Dimensions | Target Backdrop | Pass Rules |
|---|---|---|---|
| `amazon` | `1600 px` longest side (`1000 px` floor) | Pure White `#FFFFFF` | Outer 4 px border `>= 99.5%` pure white; subject fill `>= 85%` |
| `alpha` | Any | True RGBA alpha | `transparentPct >= 1.0%`; flags opaque `alpha=255` fake PNGs |
| `passport --preset us` | `600 × 600 px` (`1:1`) | `#FFFFFF` | `bgStdDev <= 10.0`; `colorDelta <= 18.0` |
| `passport --preset uk` | `600 × 750 px` (`4:5`) | `#E5E7EB` | Uniform plain light backdrop |
| `passport --preset schengen` | `413 × 531 px` (`35:45`) | `#FFFFFF` | Shadow-free backdrop for 35×45 mm @ 300 DPI |
| `passport --preset lightblue_id` | `600 × 600 px` | `#BAE6FD` | Uniform light-blue fill for regional visas/IDs |

---

## Field Notes & Limitations

- **PNG-only in the zero-dependency Node package:** To avoid shipping native binaries (`sharp` / libvips), the Node decoder reads standard 8-bit non-interlaced PNGs (RGB, RGBA, Grayscale, Gray+Alpha, Indexed+tRNS). If you need JPEG/WebP support or 300 DPI JPEG header stamping, use the Python (`pip install cutout-qa`) or Go (`github.com/yixiao-lab/cutout-qa/go`) editions in the same repository.
- **No biometric face scoring:** `auditPassportPng` verifies pixel floors, aspect ratio, and background uniformity—it does not detect eyeglasses or neutral facial expression.
- **White clothing on pure white:** White apparel touching the bottom frame edge against `#FFFFFF` can skew simple bounding-box fill estimates.

---

## Companion Online Workflow & Official References

Need to generate clean transparent PNGs or swap to pure white `#FFFFFF` product backgrounds before auditing them in CI? Test your images in our [Amazon white background cutout workflow](https://remove-bg.cc/amazon-white-background?utm_source=npm&utm_medium=readme&utm_campaign=cutout_qa_202612&utm_content=cutout-qa-npm) (unlimited free watermark-free browser downloads up to 500 px; optional one-time Full HD credit packs from `$4.99`).

- [W3C Portable Network Graphics (PNG) Specification (Third Edition)](https://www.w3.org/TR/png-3/)
- [Amazon Seller Central — Product Image Requirements (G1881)](https://sellercentral.amazon.com/help/hub/reference/external/G1881)
- [U.S. Department of State — Passport Photo Requirements](https://travel.state.gov/content/travel/en/passports/how-apply/photos.html)

*Source: `github.com/yixiao-lab/cutout-qa` — MIT Licensed, published December 21, 2026.*
