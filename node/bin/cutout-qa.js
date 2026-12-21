#!/usr/bin/env node
import {
  auditAlphaPng,
  auditAmazonPng,
  auditPassportPng,
  collectPngPaths,
} from '../src/index.mjs';

function usage() {
  console.error(`cutout-qa (Node.js, zero dependencies)

Usage:
  cutout-qa amazon   <png-file-or-dir> [--tolerance 0] [--min-side 1600] [--min-fill 85] [--json]
  cutout-qa alpha    <png-file-or-dir> [--json]
  cutout-qa passport <png-file-or-dir> [--preset us|uk|schengen|lightblue_id] [--bg white|lightblue|skyblue|gray] [--json]`);
}

function parseFlags(args) {
  const flags = {};
  const positional = [];
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    if (a === '--json') flags.json = true;
    else if (a.startsWith('--') && i + 1 < args.length) {
      flags[a.slice(2)] = args[++i];
    } else {
      positional.push(a);
    }
  }
  return { flags, positional };
}

const [cmd, ...rest] = process.argv.slice(2);
if (!cmd || cmd === '-h' || cmd === '--help') {
  usage();
  process.exit(cmd ? 0 : 2);
}

const { flags, positional } = parseFlags(rest);
const target = positional[0];
if (!target) {
  usage();
  process.exit(2);
}

const files = collectPngPaths(target);
if (files.length === 0) {
  console.error(`No .png files found at: ${target}`);
  process.exit(2);
}

let results = [];
if (cmd === 'amazon') {
  results = files.map((f) =>
    auditAmazonPng(f, {
      whiteTolerance: Number(flags.tolerance ?? 0),
      minLongestSide: Number(flags['min-side'] ?? 1600),
      minFillPct: Number(flags['min-fill'] ?? 85),
    }),
  );
} else if (cmd === 'alpha') {
  results = files.map((f) => auditAlphaPng(f));
} else if (cmd === 'passport') {
  results = files.map((f) =>
    auditPassportPng(f, {
      preset: flags.preset ?? 'us',
      bg: flags.bg ?? null,
    }),
  );
} else {
  usage();
  process.exit(2);
}

if (flags.json) {
  console.log(JSON.stringify(results, null, 2));
} else {
  for (const r of results) {
    console.log(`[${r.passed ? 'PASS' : 'FAIL'}] ${r.file} (${r.dimensions})`);
    for (const issue of r.issues) console.log(`       ! ${issue}`);
  }
}

process.exit(results.every((r) => r.passed) ? 0 : 1);
