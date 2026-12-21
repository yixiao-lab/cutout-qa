//! Pixel-level image quality auditors for Amazon pure-white (`#FFFFFF`) product
//! cutouts, true transparent PNG alpha channels, and passport/visa backgrounds.
//!
//! Built on pure-Rust PNG and JPEG decoders with zero C/FFI dependencies.

use std::fs;
use std::path::{Path, PathBuf};

use image::GenericImageView;

/// Options controlling [`audit_amazon`].
#[derive(Debug, Clone)]
pub struct AmazonOptions {
    /// Allowed RGB deviation below 255 on the outer border (default `0` for exact `#FFFFFF`).
    pub white_tolerance: u8,
    /// Minimum longest side in pixels for Amazon zoom (default `1600`).
    pub min_longest_side: u32,
    /// Minimum subject framing percentage along the longest axis (default `85.0`).
    pub min_fill_pct: f64,
    /// Outer border thickness in pixels to inspect (default `4`).
    pub border_px: u32,
}

impl Default for AmazonOptions {
    fn default() -> Self {
        Self {
            white_tolerance: 0,
            min_longest_side: 1600,
            min_fill_pct: 85.0,
            border_px: 4,
        }
    }
}

/// Output of [`audit_amazon`].
#[derive(Debug, Clone)]
pub struct AmazonResult {
    pub file: String,
    pub width: u32,
    pub height: u32,
    pub zoom_ok: bool,
    pub border_pure_white_pct: f64,
    pub subject_fill_pct: f64,
    pub passed: bool,
    pub issues: Vec<String>,
}

/// Output of [`audit_alpha`].
#[derive(Debug, Clone)]
pub struct AlphaResult {
    pub file: String,
    pub width: u32,
    pub height: u32,
    pub has_alpha_channel: bool,
    pub transparent_pct: f64,
    pub semi_transparent_edge_pct: f64,
    pub passed: bool,
    pub issues: Vec<String>,
}

/// Options controlling [`audit_passport`].
#[derive(Debug, Clone)]
pub struct PassportOptions {
    /// Preset name: `"us"`, `"uk"`, `"schengen"`, or `"lightblue_id"`.
    pub preset: String,
    /// Optional target background override: `"white"`, `"lightblue"`, `"skyblue"`, or `"gray"`.
    pub bg: Option<String>,
    /// Maximum background channel standard deviation for shadow uniformity (default `10.0`).
    pub max_std_dev: f64,
    /// Maximum Euclidean RGB distance from the target backdrop color (default `18.0`).
    pub max_color_delta: f64,
}

impl Default for PassportOptions {
    fn default() -> Self {
        Self {
            preset: "us".to_string(),
            bg: None,
            max_std_dev: 10.0,
            max_color_delta: 18.0,
        }
    }
}

/// Output of [`audit_passport`].
#[derive(Debug, Clone)]
pub struct PassportResult {
    pub preset: String,
    pub target_bg: String,
    pub file: String,
    pub width: u32,
    pub height: u32,
    pub bg_mean_rgb: [f64; 3],
    pub bg_std_dev: f64,
    pub color_delta: f64,
    pub passed: bool,
    pub issues: Vec<String>,
}

struct PresetSpec {
    min_w: u32,
    min_h: u32,
    aspect: Option<(f64, f64)>,
    default_bg: &'static str,
}

fn resolve_preset(name: &str) -> Result<PresetSpec, String> {
    match name {
        "us" => Ok(PresetSpec {
            min_w: 600,
            min_h: 600,
            aspect: Some((1.0, 0.04)),
            default_bg: "white",
        }),
        "uk" => Ok(PresetSpec {
            min_w: 600,
            min_h: 750,
            aspect: Some((0.8, 0.06)),
            default_bg: "gray",
        }),
        "schengen" => Ok(PresetSpec {
            min_w: 413,
            min_h: 531,
            aspect: Some((35.0 / 45.0, 0.05)),
            default_bg: "white",
        }),
        "lightblue_id" => Ok(PresetSpec {
            min_w: 600,
            min_h: 600,
            aspect: None,
            default_bg: "lightblue",
        }),
        other => Err(format!("Unknown preset '{other}'. Use us, uk, schengen, or lightblue_id.")),
    }
}

fn resolve_bg(name: &str) -> Result<[f64; 3], String> {
    match name {
        "white" => Ok([255.0, 255.0, 255.0]),
        "lightblue" => Ok([186.0, 230.0, 253.0]), // #BAE6FD
        "skyblue" => Ok([135.0, 206.0, 235.0]),   // #87CEEB
        "gray" => Ok([229.0, 231.0, 235.0]),      // #E5E7EB
        other => Err(format!("Unknown background '{other}'. Use white, lightblue, skyblue, or gray.")),
    }
}

/// Collect PNG and JPEG paths from a single file or directory.
pub fn collect_image_paths(target: &Path) -> Result<Vec<PathBuf>, String> {
    if target.is_file() {
        return Ok(vec![target.to_path_buf()]);
    }
    if !target.is_dir() {
        return Err(format!("Path not found: {}", target.display()));
    }
    let mut out = Vec::new();
    let entries = fs::read_dir(target).map_err(|e| e.to_string())?;
    for entry in entries.flatten() {
        let p = entry.path();
        if p.is_file() {
            if let Some(ext) = p.extension().and_then(|e| e.to_str()) {
                let lower = ext.to_ascii_lowercase();
                if lower == "png" || lower == "jpg" || lower == "jpeg" {
                    out.push(p);
                }
            }
        }
    }
    out.sort();
    Ok(out)
}

fn flatten_over_white(rgba: [u8; 4]) -> [u8; 3] {
    let a = rgba[3];
    if a == 255 {
        return [rgba[0], rgba[1], rgba[2]];
    }
    if a == 0 {
        return [255, 255, 255];
    }
    let af = a as f64 / 255.0;
    let inv = 1.0 - af;
    [
        (rgba[0] as f64 * af + 255.0 * inv).round() as u8,
        (rgba[1] as f64 * af + 255.0 * inv).round() as u8,
        (rgba[2] as f64 * af + 255.0 * inv).round() as u8,
    ]
}

fn round_to(val: f64, decimals: i32) -> f64 {
    let factor = 10_f64.powi(decimals);
    (val * factor).round() / factor
}

fn file_name(path: &Path) -> String {
    path.file_name()
        .and_then(|s| s.to_str())
        .unwrap_or("unknown")
        .to_string()
}

/// Audit a product photo against Amazon pure-white (`#FFFFFF`), zoom resolution, and 85% framing rules.
pub fn audit_amazon(path: &Path, opts: &AmazonOptions) -> Result<AmazonResult, String> {
    let img = image::open(path).map_err(|e| format!("Failed to open {}: {e}", path.display()))?;
    let (w, h) = img.dimensions();
    let rgba = img.to_rgba8();

    let ring = opts.border_px.min(w / 4).min(h / 4).max(1);
    let threshold = 255u8.saturating_sub(opts.white_tolerance);

    let mut border_total: u64 = 0;
    let mut border_white: u64 = 0;
    let mut min_x = w;
    let mut min_y = h;
    let mut max_x: Option<u32> = None;
    let mut max_y: Option<u32> = None;

    for y in 0..h {
        for x in 0..w {
            let [r, g, b] = flatten_over_white(rgba.get_pixel(x, y).0);
            let on_border = y < ring || y >= h - ring || x < ring || x >= w - ring;
            if on_border {
                border_total += 1;
                if r >= threshold && g >= threshold && b >= threshold {
                    border_white += 1;
                }
            }
            if r < 250 || g < 250 || b < 250 {
                if x < min_x {
                    min_x = x;
                }
                if y < min_y {
                    min_y = y;
                }
                max_x = Some(max_x.map_or(x, |m| m.max(x)));
                max_y = Some(max_y.map_or(y, |m| m.max(y)));
            }
        }
    }

    let border_pure_white_pct = round_to(
        (border_white as f64 / border_total.max(1) as f64) * 100.0,
        2,
    );
    let subject_fill_pct = match (max_x, max_y) {
        (Some(mx), Some(my)) if mx >= min_x && my >= min_y => {
            let bw = (mx - min_x + 1) as f64 / w as f64;
            let bh = (my - min_y + 1) as f64 / h as f64;
            round_to(bw.max(bh) * 100.0, 1)
        }
        _ => 0.0,
    };

    let longest = w.max(h);
    let zoom_ok = longest >= opts.min_longest_side;
    let mut issues = Vec::new();
    if longest < 1000 {
        issues.push(format!("Longest side {longest}px is below Amazon 1000px floor."));
    } else if !zoom_ok {
        issues.push(format!(
            "Longest side {longest}px is below {}px zoom target.",
            opts.min_longest_side
        ));
    }
    if border_pure_white_pct < 99.5 {
        issues.push(format!(
            "Border pure-white ratio is {border_pure_white_pct:.2}% (expected >= 99.5% at tol={}).",
            opts.white_tolerance
        ));
    }
    if subject_fill_pct < opts.min_fill_pct {
        issues.push(format!(
            "Subject fills {subject_fill_pct:.1}% of frame (Amazon target >= {:.1}%).",
            opts.min_fill_pct
        ));
    }

    Ok(AmazonResult {
        file: file_name(path),
        width: w,
        height: h,
        zoom_ok,
        border_pure_white_pct,
        subject_fill_pct,
        passed: issues.is_empty(),
        issues,
    })
}

/// Verify whether a PNG carries genuine transparency vs. an opaque fake RGBA canvas.
pub fn audit_alpha(path: &Path) -> Result<AlphaResult, String> {
    let img = image::open(path).map_err(|e| format!("Failed to open {}: {e}", path.display()))?;
    let (w, h) = img.dimensions();
    let has_alpha_channel = img.color().has_alpha();
    if !has_alpha_channel {
        return Ok(AlphaResult {
            file: file_name(path),
            width: w,
            height: h,
            has_alpha_channel: false,
            transparent_pct: 0.0,
            semi_transparent_edge_pct: 0.0,
            passed: false,
            issues: vec!["Image has no alpha channel (not a transparent PNG).".to_string()],
        });
    }

    let rgba = img.to_rgba8();
    let total = (w as u64 * h as u64).max(1);
    let mut any_transparent: u64 = 0;
    let mut semi_transparent: u64 = 0;

    for px in rgba.pixels() {
        let a = px.0[3];
        if a < 255 {
            any_transparent += 1;
            if a > 0 {
                semi_transparent += 1;
            }
        }
    }

    let transparent_pct = round_to((any_transparent as f64 / total as f64) * 100.0, 2);
    let semi_transparent_edge_pct = round_to((semi_transparent as f64 / total as f64) * 100.0, 2);

    let mut issues = Vec::new();
    if any_transparent == 0 {
        issues.push("Fake transparent file: alpha channel present, but 100% of pixels are opaque (alpha=255).".to_string());
    } else if transparent_pct < 1.0 {
        issues.push(format!(
            "Only {transparent_pct:.2}% transparent pixels found; background may still be baked in."
        ));
    }

    Ok(AlphaResult {
        file: file_name(path),
        width: w,
        height: h,
        has_alpha_channel: true,
        transparent_pct,
        semi_transparent_edge_pct,
        passed: issues.is_empty(),
        issues,
    })
}

/// Audit a passport or visa photo for minimum dimensions, aspect ratio, shadow uniformity, and backdrop color.
pub fn audit_passport(path: &Path, opts: &PassportOptions) -> Result<PassportResult, String> {
    let spec = resolve_preset(&opts.preset)?;
    let bg_name = opts.bg.as_deref().unwrap_or(spec.default_bg);
    let target = resolve_bg(bg_name)?;

    let img = image::open(path).map_err(|e| format!("Failed to open {}: {e}", path.display()))?;
    let (w, h) = img.dimensions();
    let rgba = img.to_rgba8();

    let top_h = ((h as f64 * 0.12) as u32).max(1);
    let side_h = ((h as f64 * 0.45) as u32).max(top_h);
    let side_w = ((w as f64 * 0.12) as u32).max(1);

    let mut samples: Vec<[f64; 3]> = Vec::new();
    for y in 0..top_h {
        for x in 0..w {
            let [r, g, b] = flatten_over_white(rgba.get_pixel(x, y).0);
            samples.push([r as f64, g as f64, b as f64]);
        }
    }
    for y in top_h..side_h {
        for x in 0..side_w {
            let [r, g, b] = flatten_over_white(rgba.get_pixel(x, y).0);
            samples.push([r as f64, g as f64, b as f64]);
        }
        for x in (w - side_w)..w {
            let [r, g, b] = flatten_over_white(rgba.get_pixel(x, y).0);
            samples.push([r as f64, g as f64, b as f64]);
        }
    }

    let n = samples.len().max(1) as f64;
    let mut sum = [0.0; 3];
    for s in &samples {
        sum[0] += s[0];
        sum[1] += s[1];
        sum[2] += s[2];
    }
    let mean = [sum[0] / n, sum[1] / n, sum[2] / n];

    let mut var = [0.0; 3];
    for s in &samples {
        var[0] += (s[0] - mean[0]).powi(2);
        var[1] += (s[1] - mean[1]).powi(2);
        var[2] += (s[2] - mean[2]).powi(2);
    }
    let bg_std_dev = round_to(
        ((var[0] / n).sqrt() + (var[1] / n).sqrt() + (var[2] / n).sqrt()) / 3.0,
        2,
    );
    let color_delta = round_to(
        ((mean[0] - target[0]).powi(2)
            + (mean[1] - target[1]).powi(2)
            + (mean[2] - target[2]).powi(2))
        .sqrt(),
        1,
    );

    let mut issues = Vec::new();
    if w < spec.min_w || h < spec.min_h {
        issues.push(format!(
            "Dimensions {w}x{h} below {} minimum {}x{}.",
            opts.preset, spec.min_w, spec.min_h
        ));
    }
    if let Some((expected, tol)) = spec.aspect {
        let actual = w as f64 / h.max(1) as f64;
        if (actual - expected).abs() > tol {
            issues.push(format!(
                "Aspect ratio {actual:.3} does not match {} spec ({expected:.3}).",
                opts.preset
            ));
        }
    }
    if bg_std_dev > opts.max_std_dev {
        issues.push(format!(
            "Background shadow variance too high (std_dev={bg_std_dev:.2} > {:.1}).",
            opts.max_std_dev
        ));
    }
    if color_delta > opts.max_color_delta {
        issues.push(format!(
            "Background RGB({:.1}, {:.1}, {:.1}) deviates from {bg_name} by {color_delta:.1} (max {:.1}).",
            mean[0], mean[1], mean[2], opts.max_color_delta
        ));
    }

    Ok(PassportResult {
        preset: opts.preset.clone(),
        target_bg: bg_name.to_string(),
        file: file_name(path),
        width: w,
        height: h,
        bg_mean_rgb: [round_to(mean[0], 1), round_to(mean[1], 1), round_to(mean[2], 1)],
        bg_std_dev,
        color_delta,
        passed: issues.is_empty(),
        issues,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use image::{ImageBuffer, Rgba};
    use std::time::{SystemTime, UNIX_EPOCH};

    fn tmp_dir(tag: &str) -> PathBuf {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let dir = std::env::temp_dir().join(format!("cutout_qa_{tag}_{nanos}"));
        fs::create_dir_all(&dir).unwrap();
        dir
    }

    #[test]
    fn amazon_pass_and_off_white_fail() {
        let dir = tmp_dir("amz");
        let pass_path = dir.join("mug_pass.png");
        let pass_img = ImageBuffer::from_fn(1600, 1600, |x, y| {
            if (240..=1360).contains(&x) && (96..=1504).contains(&y) {
                Rgba([40u8, 75, 130, 255])
            } else {
                Rgba([255u8, 255, 255, 255])
            }
        });
        pass_img.save(&pass_path).unwrap();
        let res = audit_amazon(&pass_path, &AmazonOptions::default()).unwrap();
        assert!(res.passed);
        assert_eq!(res.border_pure_white_pct, 100.0);
        assert!(res.subject_fill_pct >= 85.0);

        let fail_path = dir.join("offwhite_fail.png");
        let fail_img = ImageBuffer::from_fn(1600, 1600, |x, y| {
            if (450..=1150).contains(&x) && (450..=1150).contains(&y) {
                Rgba([30u8, 30, 30, 255])
            } else {
                Rgba([252u8, 252, 252, 255])
            }
        });
        fail_img.save(&fail_path).unwrap();
        let fail_res = audit_amazon(&fail_path, &AmazonOptions::default()).unwrap();
        assert!(!fail_res.passed);
        assert_eq!(fail_res.border_pure_white_pct, 0.0);
        assert!(fail_res.subject_fill_pct < 85.0);

        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn alpha_fake_vs_real() {
        let dir = tmp_dir("alpha");
        let fake_path = dir.join("fake.png");
        ImageBuffer::from_pixel(120, 120, Rgba([240u8, 240, 240, 255]))
            .save(&fake_path)
            .unwrap();
        let fake_res = audit_alpha(&fake_path).unwrap();
        assert!(!fake_res.passed);
        assert_eq!(fake_res.transparent_pct, 0.0);

        let real_path = dir.join("real.png");
        let real_img = ImageBuffer::from_fn(120, 120, |x, y| {
            if (30..90).contains(&x) && (30..90).contains(&y) {
                let edge = x == 30 || x == 89 || y == 30 || y == 89;
                Rgba([20u8, 120, 200, if edge { 128 } else { 255 }])
            } else {
                Rgba([0u8, 0, 0, 0])
            }
        });
        real_img.save(&real_path).unwrap();
        let real_res = audit_alpha(&real_path).unwrap();
        assert!(real_res.passed);
        assert!(real_res.transparent_pct > 50.0);
        assert!(real_res.semi_transparent_edge_pct > 0.0);

        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn passport_lightblue_pass_and_shadow_fail() {
        let dir = tmp_dir("passport");
        let lb_path = dir.join("lightblue.png");
        ImageBuffer::from_pixel(600, 600, Rgba([186u8, 230, 253, 255]))
            .save(&lb_path)
            .unwrap();
        let lb_opts = PassportOptions {
            preset: "lightblue_id".to_string(),
            ..PassportOptions::default()
        };
        let lb_res = audit_passport(&lb_path, &lb_opts).unwrap();
        assert!(lb_res.passed);
        assert_eq!(lb_res.color_delta, 0.0);

        let shadow_path = dir.join("shadow.png");
        let shadow_img = ImageBuffer::from_fn(600, 600, |x, _y| {
            let v = (250.0 - (x as f64 / 600.0) * 90.0) as u8;
            Rgba([v, v.saturating_sub(5), v.saturating_sub(10), 255])
        });
        shadow_img.save(&shadow_path).unwrap();
        let shadow_res = audit_passport(&shadow_path, &PassportOptions::default()).unwrap();
        assert!(!shadow_res.passed);
        assert!(shadow_res.bg_std_dev > 10.0);

        let _ = fs::remove_dir_all(&dir);
    }
}
