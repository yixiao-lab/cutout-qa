import assert from 'node:assert/strict';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import {
  auditAlphaPng,
  auditAmazonPng,
  auditPassportPng,
  encodeRgbaPng,
} from '../src/index.mjs';

function makeRgba(width, height, fillFn) {
  const buf = new Uint8Array(width * height * 4);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const [r, g, b, a] = fillFn(x, y);
      const i = (y * width + x) * 4;
      buf[i] = r;
      buf[i + 1] = g;
      buf[i + 2] = b;
      buf[i + 3] = a;
    }
  }
  return encodeRgbaPng(width, height, buf);
}

test('auditAmazonPng passes compliant pure-white 88% fill and rejects off-white', () => {
  const dir = mkdtempSync(join(tmpdir(), 'cutout-qa-'));
  try {
    const passPath = join(dir, 'mug_pass.png');
    writeFileSync(
      passPath,
      makeRgba(1600, 1600, (x, y) =>
        x >= 240 && x <= 1360 && y >= 96 && y <= 1504 ? [40, 75, 130, 255] : [255, 255, 255, 255],
      ),
    );
    const passRes = auditAmazonPng(passPath);
    assert.equal(passRes.passed, true);
    assert.equal(passRes.borderPureWhitePct, 100);
    assert.ok(passRes.subjectFillPct >= 85);

    const failPath = join(dir, 'offwhite_fail.png');
    writeFileSync(
      failPath,
      makeRgba(1600, 1600, (x, y) =>
        x >= 450 && x <= 1150 && y >= 450 && y <= 1150 ? [30, 30, 30, 255] : [252, 252, 252, 255],
      ),
    );
    const failRes = auditAmazonPng(failPath, { whiteTolerance: 0 });
    assert.equal(failRes.passed, false);
    assert.equal(failRes.borderPureWhitePct, 0);
    assert.ok(failRes.subjectFillPct < 85);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test('auditAlphaPng distinguishes fake opaque RGBA from feathered transparent PNG', () => {
  const dir = mkdtempSync(join(tmpdir(), 'cutout-qa-'));
  try {
    const fakePath = join(dir, 'fake.png');
    writeFileSync(fakePath, makeRgba(120, 120, () => [240, 240, 240, 255]));
    const fakeRes = auditAlphaPng(fakePath);
    assert.equal(fakeRes.passed, false);
    assert.equal(fakeRes.transparentPct, 0);

    const realPath = join(dir, 'real.png');
    writeFileSync(
      realPath,
      makeRgba(120, 120, (x, y) => {
        if (x >= 30 && x < 90 && y >= 30 && y < 90) {
          const edge = x === 30 || x === 89 || y === 30 || y === 89;
          return [20, 120, 200, edge ? 128 : 255];
        }
        return [0, 0, 0, 0];
      }),
    );
    const realRes = auditAlphaPng(realPath);
    assert.equal(realRes.passed, true);
    assert.ok(realRes.transparentPct > 50);
    assert.ok(realRes.semiTransparentEdgePct > 0);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test('auditPassportPng passes light-blue #BAE6FD and rejects shadowed wall', () => {
  const dir = mkdtempSync(join(tmpdir(), 'cutout-qa-'));
  try {
    const lbPath = join(dir, 'lightblue.png');
    writeFileSync(lbPath, makeRgba(600, 600, () => [186, 230, 253, 255]));
    const lbRes = auditPassportPng(lbPath, { preset: 'lightblue_id' });
    assert.equal(lbRes.passed, true);
    assert.equal(lbRes.colorDelta, 0);

    const shadowPath = join(dir, 'shadow.png');
    writeFileSync(
      shadowPath,
      makeRgba(600, 600, (x) => {
        const v = Math.floor(250 - (x / 600) * 90);
        return [v, v - 5, v - 10, 255];
      }),
    );
    const shadowRes = auditPassportPng(shadowPath, { preset: 'us' });
    assert.equal(shadowRes.passed, false);
    assert.ok(shadowRes.bgStdDev > 10);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});
