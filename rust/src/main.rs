use std::env;
use std::path::PathBuf;
use std::process;

use cutout_qa::{
    audit_alpha, audit_amazon, audit_passport, collect_image_paths, AmazonOptions, PassportOptions,
};

fn usage() {
    eprintln!(
        "cutout-qa (Rust) — Audit Amazon #FFFFFF cutouts, transparent PNGs & passport photos

Usage:
  cutout-qa amazon   <file-or-dir> [--tolerance 0] [--min-side 1600] [--min-fill 85]
  cutout-qa alpha    <file-or-dir>
  cutout-qa passport <file-or-dir> [--preset us|uk|schengen|lightblue_id] [--bg white|lightblue|skyblue|gray]"
    );
}

fn main() {
    let args: Vec<String> = env::args().skip(1).collect();
    if args.is_empty() || args[0] == "-h" || args[0] == "--help" {
        usage();
        process::exit(if args.is_empty() { 2 } else { 0 });
    }

    let cmd = args[0].as_str();
    let mut target: Option<PathBuf> = None;
    let mut tolerance: u8 = 0;
    let mut min_side: u32 = 1600;
    let mut min_fill: f64 = 85.0;
    let mut preset = "us".to_string();
    let mut bg: Option<String> = None;

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--tolerance" if i + 1 < args.len() => {
                tolerance = args[i + 1].parse().unwrap_or(0);
                i += 2;
            }
            "--min-side" if i + 1 < args.len() => {
                min_side = args[i + 1].parse().unwrap_or(1600);
                i += 2;
            }
            "--min-fill" if i + 1 < args.len() => {
                min_fill = args[i + 1].parse().unwrap_or(85.0);
                i += 2;
            }
            "--preset" if i + 1 < args.len() => {
                preset = args[i + 1].clone();
                i += 2;
            }
            "--bg" if i + 1 < args.len() => {
                bg = Some(args[i + 1].clone());
                i += 2;
            }
            other if !other.starts_with("--") && target.is_none() => {
                target = Some(PathBuf::from(other));
                i += 1;
            }
            _ => {
                i += 1;
            }
        }
    }

    let target = match target {
        Some(t) => t,
        None => {
            usage();
            process::exit(2);
        }
    };

    let files = match collect_image_paths(&target) {
        Ok(f) if !f.is_empty() => f,
        Ok(_) => {
            eprintln!("No PNG/JPEG files found at: {}", target.display());
            process::exit(2);
        }
        Err(e) => {
            eprintln!("error: {e}");
            process::exit(2);
        }
    };

    let mut all_pass = true;
    match cmd {
        "amazon" => {
            let opts = AmazonOptions {
                white_tolerance: tolerance,
                min_longest_side: min_side,
                min_fill_pct: min_fill,
                ..AmazonOptions::default()
            };
            for f in files {
                match audit_amazon(&f, &opts) {
                    Ok(r) => {
                        if !r.passed {
                            all_pass = false;
                        }
                        println!(
                            "[{}] {} ({}x{}) white={:.2}% fill={:.1}%",
                            if r.passed { "PASS" } else { "FAIL" },
                            r.file,
                            r.width,
                            r.height,
                            r.border_pure_white_pct,
                            r.subject_fill_pct
                        );
                        for issue in r.issues {
                            println!("       ! {issue}");
                        }
                    }
                    Err(e) => {
                        eprintln!("error: {e}");
                        all_pass = false;
                    }
                }
            }
        }
        "alpha" => {
            for f in files {
                match audit_alpha(&f) {
                    Ok(r) => {
                        if !r.passed {
                            all_pass = false;
                        }
                        println!(
                            "[{}] {} ({}x{}) transparent={:.2}% semi_edge={:.2}%",
                            if r.passed { "PASS" } else { "FAIL" },
                            r.file,
                            r.width,
                            r.height,
                            r.transparent_pct,
                            r.semi_transparent_edge_pct
                        );
                        for issue in r.issues {
                            println!("       ! {issue}");
                        }
                    }
                    Err(e) => {
                        eprintln!("error: {e}");
                        all_pass = false;
                    }
                }
            }
        }
        "passport" => {
            let opts = PassportOptions {
                preset,
                bg,
                ..PassportOptions::default()
            };
            for f in files {
                match audit_passport(&f, &opts) {
                    Ok(r) => {
                        if !r.passed {
                            all_pass = false;
                        }
                        println!(
                            "[{}] {} ({}x{}) bg={:?} std={:.2} delta={:.1}",
                            if r.passed { "PASS" } else { "FAIL" },
                            r.file,
                            r.width,
                            r.height,
                            r.bg_mean_rgb,
                            r.bg_std_dev,
                            r.color_delta
                        );
                        for issue in r.issues {
                            println!("       ! {issue}");
                        }
                    }
                    Err(e) => {
                        eprintln!("error: {e}");
                        all_pass = false;
                    }
                }
            }
        }
        _ => {
            usage();
            process::exit(2);
        }
    }

    process::exit(if all_pass { 0 } else { 1 });
}
