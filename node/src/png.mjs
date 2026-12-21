/**
 * Zero-dependency 8-bit PNG decoder & encoder using Node's built-in node:zlib.
 * Supports non-interlaced PNG color types 0 (Gray), 2 (RGB), 3 (Indexed), 4 (Gray+Alpha), and 6 (RGBA).
 */

import { deflateSync, inflateSync } from 'node:zlib';

const PNG_SIG = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);

const CRC_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) {
      c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    }
    table[n] = c >>> 0;
  }
  return table;
})();

function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i++) {
    c = CRC_TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  }
  return (c ^ 0xffffffff) >>> 0;
}

function paethPredictor(a, b, c) {
  const p = a + b - c;
  const pa = Math.abs(p - a);
  const pb = Math.abs(p - b);
  const pc = Math.abs(p - c);
  if (pa <= pb && pa <= pc) return a;
  if (pb <= pc) return b;
  return c;
}

/**
 * Decode a PNG Buffer into RGBA pixels (Uint8Array of length width * height * 4).
 * @param {Buffer} buffer
 */
export function decodePng(buffer) {
  if (!Buffer.isBuffer(buffer) || buffer.length < 33 || !buffer.subarray(0, 8).equals(PNG_SIG)) {
    throw new Error('Not a valid PNG file.');
  }

  let offset = 8;
  let width = 0;
  let height = 0;
  let bitDepth = 0;
  let colorType = 0;
  let interlace = 0;
  let palette = null;
  let trns = null;
  const idatChunks = [];

  while (offset + 8 <= buffer.length) {
    const length = buffer.readUInt32BE(offset);
    const type = buffer.toString('ascii', offset + 4, offset + 8);
    const dataStart = offset + 8;
    const dataEnd = dataStart + length;
    if (dataEnd + 4 > buffer.length) break;

    if (type === 'IHDR') {
      width = buffer.readUInt32BE(dataStart);
      height = buffer.readUInt32BE(dataStart + 4);
      bitDepth = buffer[dataStart + 8];
      colorType = buffer[dataStart + 9];
      interlace = buffer[dataStart + 12];
    } else if (type === 'PLTE') {
      palette = buffer.subarray(dataStart, dataEnd);
    } else if (type === 'tRNS') {
      trns = buffer.subarray(dataStart, dataEnd);
    } else if (type === 'IDAT') {
      idatChunks.push(buffer.subarray(dataStart, dataEnd));
    } else if (type === 'IEND') {
      break;
    }
    offset = dataEnd + 4;
  }

  if (!width || !height) throw new Error('Missing PNG IHDR metadata.');
  if (bitDepth !== 8) throw new Error(`Unsupported PNG bit depth: ${bitDepth} (only 8-bit supported).`);
  if (interlace !== 0) throw new Error('Interlaced (Adam7) PNGs are not supported in the zero-dep decoder.');

  const channelsByType = { 0: 1, 2: 3, 3: 1, 4: 2, 6: 4 };
  const bpp = channelsByType[colorType];
  if (!bpp) throw new Error(`Unsupported PNG color type: ${colorType}.`);

  const inflated = inflateSync(Buffer.concat(idatChunks));
  const stride = width * bpp;
  const raw = new Uint8Array(height * stride);

  let inPos = 0;
  for (let y = 0; y < height; y++) {
    const filterType = inflated[inPos++];
    const rowStart = y * stride;
    const prevRowStart = (y - 1) * stride;

    for (let x = 0; x < stride; x++) {
      const filt = inflated[inPos++];
      const a = x >= bpp ? raw[rowStart + x - bpp] : 0;
      const b = y > 0 ? raw[prevRowStart + x] : 0;
      const c = x >= bpp && y > 0 ? raw[prevRowStart + x - bpp] : 0;

      let recon = filt;
      if (filterType === 1) recon = (filt + a) & 0xff;
      else if (filterType === 2) recon = (filt + b) & 0xff;
      else if (filterType === 3) recon = (filt + ((a + b) >> 1)) & 0xff;
      else if (filterType === 4) recon = (filt + paethPredictor(a, b, c)) & 0xff;
      else if (filterType !== 0) throw new Error(`Invalid PNG filter type: ${filterType}`);

      raw[rowStart + x] = recon;
    }
  }

  const rgba = new Uint8Array(width * height * 4);
  const hasAlphaBand = colorType === 4 || colorType === 6 || (colorType === 3 && trns !== null);

  for (let i = 0, p = 0; i < width * height; i++, p += 4) {
    if (colorType === 6) {
      const s = i * 4;
      rgba[p] = raw[s];
      rgba[p + 1] = raw[s + 1];
      rgba[p + 2] = raw[s + 2];
      rgba[p + 3] = raw[s + 3];
    } else if (colorType === 2) {
      const s = i * 3;
      rgba[p] = raw[s];
      rgba[p + 1] = raw[s + 1];
      rgba[p + 2] = raw[s + 2];
      rgba[p + 3] = 255;
    } else if (colorType === 4) {
      const s = i * 2;
      rgba[p] = rgba[p + 1] = rgba[p + 2] = raw[s];
      rgba[p + 3] = raw[s + 1];
    } else if (colorType === 0) {
      rgba[p] = rgba[p + 1] = rgba[p + 2] = raw[i];
      rgba[p + 3] = 255;
    } else if (colorType === 3) {
      if (!palette) throw new Error('Indexed PNG missing PLTE chunk.');
      const idx = raw[i];
      rgba[p] = palette[idx * 3] ?? 0;
      rgba[p + 1] = palette[idx * 3 + 1] ?? 0;
      rgba[p + 2] = palette[idx * 3 + 2] ?? 0;
      rgba[p + 3] = trns && idx < trns.length ? trns[idx] : 255;
    }
  }

  return { width, height, colorType, hasAlphaBand, data: rgba };
}

function makeChunk(type, data) {
  const typeBuf = Buffer.from(type, 'ascii');
  const lenBuf = Buffer.alloc(4);
  lenBuf.writeUInt32BE(data.length, 0);
  const crcBuf = Buffer.alloc(4);
  crcBuf.writeUInt32BE(crc32(Buffer.concat([typeBuf, data])), 0);
  return Buffer.concat([lenBuf, typeBuf, data, crcBuf]);
}

/**
 * Encode RGBA pixel data into a standard 8-bit PNG Buffer (handy for fixtures & tests).
 */
export function encodeRgbaPng(width, height, rgba) {
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(width, 0);
  ihdr.writeUInt32BE(height, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 6; // RGBA
  ihdr[10] = 0;
  ihdr[11] = 0;
  ihdr[12] = 0;

  const stride = width * 4;
  const raw = Buffer.alloc(height * (1 + stride));
  for (let y = 0; y < height; y++) {
    const outRow = y * (1 + stride);
    raw[outRow] = 0; // filter None
    const inRow = y * stride;
    raw.set(rgba.subarray(inRow, inRow + stride), outRow + 1);
  }

  const compressed = deflateSync(raw);
  return Buffer.concat([
    PNG_SIG,
    makeChunk('IHDR', ihdr),
    makeChunk('IDAT', compressed),
    makeChunk('IEND', Buffer.alloc(0)),
  ]);
}
