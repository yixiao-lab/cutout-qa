# Passport & Visa 300 DPI Background QA

Home-lit ID photos most commonly fail online portals due to uneven wall shadows (`std_dev > 10`), warm indoor color casts, or under-resolution quick exports (`< 600 px`).

## Built-in Presets

| Preset | Minimum Dimensions | Aspect Ratio | Default Background |
|---|---|---|---|
| `us` | `600 × 600 px` | `1:1` (`±0.04`) | Pure White `#FFFFFF` |
| `uk` | `600 × 750 px` | `4:5` (`±0.06`) | Light Gray `#E5E7EB` |
| `schengen` | `413 × 531 px` (`35×45 mm` @ 300 DPI) | `35:45` (`±0.05`) | Pure White `#FFFFFF` |
| `lightblue_id` | `600 × 600 px` | Flexible | Light Blue `#BAE6FD` (`186, 230, 253`) |

## Usage

```bash
# Verify US 2x2 white-background passport photo
cutout-qa passport ./id-photos --preset us

# Verify light-blue visa/ID photo (#BAE6FD)
cutout-qa passport ./id-photos --preset lightblue_id --bg lightblue

# Stamp explicit 300 DPI header without resizing
cutout-qa stamp-dpi ./raw.png ./print_ready_300dpi.jpg --dpi 300
```

## Limitations

`cutout-qa` validates pixel dimensions, aspect ratio, background uniformity, and RGB color delta—it does **not** score eye-level geometry, neutral facial expression, or eyeglass glare.
