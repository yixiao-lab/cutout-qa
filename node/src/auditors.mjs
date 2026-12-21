import { readdirSync, readFileSync, statSync } from 'node:fs';
import { basename, extname, join } from 'node:path';
import { decodePng } from './png.mjs';

export const PASSPORT_BG_COLORS = {
  white: [255, 255, 255],
  lightblue: [186, 230, 253], // #BAE6FD
  skyblue: [135, 206, 235],   // #87CEEB
  gray: [229, 231, 235],      // #E5E7EB
};

export const PASSPORT_PRESETS = {
  us: { label: 'US Passport / DS-160 (2x2 in, 1:1)', minW: 600, minH: 600, aspect: 1.0, aspectTol: 0.04, defaultBg: 'white' },
  uk: { label: 'UK Digital Passport (600x750+ px)', minW: 600, minH: 750, aspect: 0.8, aspectTol: 0.06, defaultBg: 'gray' },
  schengen: { label: 'Schengen / EU 35x45 mm (413x531+ px @ 300 DPI)', minW: 413, minH: 531, aspect: 35 / 45, aspectTol: 0.05, defaultBg: 'white' },
  lightblue_id: { label: 'Light Blue ID / Visa (600x600+ px)', minW: 600, minH: 600, aspect: null, aspectTol: 0, defaultBg: 'lightblue' },
};

export function collectPngPaths(targetPath) {
  const st = statSync(targetPath);
  if (st.isFile()) return [targetPath];
  if (!st.isDirectory()) throw new Error(`Path is not a file or directory: ${targetPath}`);
  return readdirSync(targetPath)
    .filter((f) => extname(f).toLowerCase() === '.png')
    .sort()
    .map((f) => join(targetPath, f));
}

function flattenOverWhite(data, idx) {
  const a = data[idx + 3];
  if (a === 255) return [data[idx], data[idx + 1], data[idx + 2]];
  if (a === 0) return [255, 255, 255];
  const alpha = a / 255;
  const inv = 1 - alpha;
  return [
    Math.round(data[idx] * alpha + 255 * inv),
    Math.round(data[idx + 1] * alpha + 255 * inv),
    Math.round(data[idx + 2] * alpha + 255 * inv),
  ];
}

function roundTo(val, places) {
  const p = 10 ** places;
  return Math.round(val * p) / p;
}

export function auditAmazonPng(filePath, options = {}) {
  const {
    whiteTolerance = 0,
    minLongestSide = 1600,
    minFillPct = 85.0,
    borderPx = 4,
  } = options;

  const { width, height, hasAlphaBand, data } = decodePng(readFileSync(filePath));
  const ring = Math.max(1, Math.min(borderPx, Math.floor(width / 4), Math.floor(height / 4)));
  const threshold = Math.max(0, 255 - whiteTolerance);

  let borderTotal = 0;
  let borderWhite = 0;
  let minX = width;
  let minY = height;
  let maxX = -1;
  let maxY = -1;

  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const idx = (y * width + x) * 4;
      const [r, g, b] = flattenOverWhite(data, idx);
      const onBorder = y < ring || y >= height - ring || x < ring || x >= width - ring;
      if (onBorder) {
        borderTotal++;
        if (r >= threshold && g >= threshold && b >= threshold) borderWhite++;
      }
      if (r < 250 || g < 250 || b < 250) {
        if (x < minX) minX = x;
        if (x > maxX) maxX = x;
        if (y < minY) minY = y;
        if (y > maxY) maxY = y;
      }
    }
  }

  const borderPureWhitePct = roundTo((borderWhite / Math.max(1, borderTotal)) * 100, 2);
  let subjectFillPct = 0;
  if (maxX >= minX && maxY >= minY) {
    const bw = (maxX - minX + 1) / width;
    const bh = (maxY - minY + 1) / height;
    subjectFillPct = roundTo(Math.max(bw, bh) * 100, 1);
  }

  const longest = Math.max(width, height);
  const zoomOk = longest >= minLongestSide;
  const issues = [];

  if (longest < 1000) {
    issues.push(`Longest side ${longest}px is below Amazon 1000px floor.`);
  } else if (!zoomOk) {
    issues.push(`Longest side ${longest}px is below ${minLongestSide}px zoom target.`);
  }
  if (borderPureWhitePct < 99.5) {
    issues.push(`Border pure-white ratio is ${borderPureWhitePct}% (expected >= 99.5% at tol=${whiteTolerance}).`);
  }
  if (subjectFillPct < minFillPct) {
    issues.push(`Subject fills ${subjectFillPct}% of frame (Amazon target >= ${minFillPct}%).`);
  }

  return {
    check: 'amazon',
    file: basename(filePath),
    dimensions: `${width}x${height}`,
    hasAlphaBand,
    zoomOk,
    borderPureWhitePct,
    subjectFillPct,
    passed: issues.length === 0,
    issues,
  };
}

export function auditAlphaPng(filePath) {
  const { width, height, hasAlphaBand, data } = decodePng(readFileSync(filePath));
  if (!hasAlphaBand) {
    return {
      check: 'alpha',
      file: basename(filePath),
      dimensions: `${width}x${height}`,
      hasAlphaBand: false,
      transparentPct: 0,
      semiTransparentEdgePct: 0,
      passed: false,
      issues: ['PNG has no alpha channel (RGB/Grayscale only).'],
    };
  }

  const total = Math.max(1, width * height);
  let anyTransparent = 0;
  let semiTransparent = 0;

  for (let i = 3; i < data.length; i += 4) {
    const a = data[i];
    if (a < 255) {
      anyTransparent++;
      if (a > 0) semiTransparent++;
    }
  }

  const transparentPct = roundTo((anyTransparent / total) * 100, 2);
  const semiTransparentEdgePct = roundTo((semiTransparent / total) * 100, 2);
  const issues = [];

  if (anyTransparent === 0) {
    issues.push('Fake transparent PNG: RGBA channel present, but 100% of pixels are opaque (alpha=255).');
  } else if (transparentPct < 1.0) {
    issues.push(`Only ${transparentPct}% transparent pixels found; background may still be baked in.`);
  }

  return {
    check: 'alpha',
    file: basename(filePath),
    dimensions: `${width}x${height}`,
    hasAlphaBand: true,
    transparentPct,
    semiTransparentEdgePct,
    passed: issues.length === 0,
    issues,
  };
}

export function auditPassportPng(filePath, options = {}) {
  const {
    preset = 'us',
    bg = null,
    maxStdDev = 10.0,
    maxColorDelta = 18.0,
  } = options;

  const spec = PASSPORT_PRESETS[preset];
  if (!spec) throw new Error(`Unknown preset "${preset}".`);
  const bgName = bg || spec.defaultBg;
  const target = PASSPORT_BG_COLORS[bgName];
  if (!target) throw new Error(`Unknown background "${bgName}".`);

  const { width, height, data } = decodePng(readFileSync(filePath));
  const topH = Math.max(1, Math.floor(height * 0.12));
  const sideH = Math.max(topH, Math.floor(height * 0.45));
  const sideW = Math.max(1, Math.floor(width * 0.12));

  const samples = [];
  for (let y = 0; y < topH; y++) {
    for (let x = 0; x < width; x++) {
      samples.push(flattenOverWhite(data, (y * width + x) * 4));
    }
  }
  for (let y = topH; y < sideH; y++) {
    for (let x = 0; x < sideW; x++) {
      samples.push(flattenOverWhite(data, (y * width + x) * 4));
    }
    for (let x = width - sideW; x < width; x++) {
      samples.push(flattenOverWhite(data, (y * width + x) * 4));
    }
  }

  const n = Math.max(1, samples.length);
  let sumR = 0;
  let sumG = 0;
  let sumB = 0;
  for (const [r, g, b] of samples) {
    sumR += r;
    sumG += g;
    sumB += b;
  }
  const meanR = sumR / n;
  const meanG = sumG / n;
  const meanB = sumB / n;

  let varR = 0;
  let varG = 0;
  let varB = 0;
  for (const [r, g, b] of samples) {
    varR += (r - meanR) ** 2;
    varG += (g - meanG) ** 2;
    varB += (b - meanB) ** 2;
  }

  const bgStdDev = roundTo((Math.sqrt(varR / n) + Math.sqrt(varG / n) + Math.sqrt(varB / n)) / 3, 2);
  const colorDelta = roundTo(
    Math.hypot(meanR - target[0], meanG - target[1], meanB - target[2]),
    1,
  );

  const issues = [];
  if (width < spec.minW || height < spec.minH) {
    issues.push(`Dimensions ${width}x${height} below ${preset} minimum ${spec.minW}x${spec.minH}.`);
  }
  if (spec.aspect !== null) {
    const actual = width / Math.max(1, height);
    if (Math.abs(actual - spec.aspect) > spec.aspectTol) {
      issues.push(`Aspect ratio ${roundTo(actual, 3)} does not match ${preset} spec (${roundTo(spec.aspect, 3)}).`);
    }
  }
  if (bgStdDev > maxStdDev) {
    issues.push(`Background shadow variance too high (stdDev=${bgStdDev} > ${maxStdDev}).`);
  }
  if (colorDelta > maxColorDelta) {
    issues.push(`Background RGB(${roundTo(meanR, 1)}, ${roundTo(meanG, 1)}, ${roundTo(meanB, 1)}) deviates from ${bgName} by ${colorDelta} (max ${maxColorDelta}).`);
  }

  return {
    check: 'passport',
    preset,
    targetBg: bgName,
    file: basename(filePath),
    dimensions: `${width}x${height}`,
    bgMeanRgb: [roundTo(meanR, 1), roundTo(meanG, 1), roundTo(meanB, 1)],
    bgStdDev,
    colorDelta,
    passed: issues.length === 0,
    issues,
  };
}
