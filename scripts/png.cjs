// Minimal PNG codec (8-bit, non-interlaced) so brand variants need no packages.
const zlib = require('node:zlib');
const CHANNELS = {0: 1, 2: 3, 4: 2, 6: 4};
function chunks(buf) {
  const out = [];
  for (let o = 8; o < buf.length;) {
    const len = buf.readUInt32BE(o), type = buf.toString('ascii', o + 4, o + 8);
    out.push({type, data: buf.subarray(o + 8, o + 8 + len)}); o += 12 + len;
  }
  return out;
}
function decode(buf) {
  const parts = chunks(buf), ih = parts.find(c => c.type === 'IHDR').data;
  const width = ih.readUInt32BE(0), height = ih.readUInt32BE(4), depth = ih[8], color = ih[9], interlace = ih[12];
  if (depth !== 8 || interlace || !CHANNELS[color]) throw new Error('Unsupported PNG layout');
  const ch = CHANNELS[color], stride = width * ch;
  const raw = zlib.inflateSync(Buffer.concat(parts.filter(c => c.type === 'IDAT').map(c => c.data)));
  const px = Buffer.alloc(stride * height);
  for (let y = 0; y < height; y++) {
    const f = raw[y * (stride + 1)], line = raw.subarray(y * (stride + 1) + 1, (y + 1) * (stride + 1));
    for (let x = 0; x < stride; x++) {
      const a = x >= ch ? px[y * stride + x - ch] : 0, b = y ? px[(y - 1) * stride + x] : 0,
        c = x >= ch && y ? px[(y - 1) * stride + x - ch] : 0;
      let v = line[x];
      if (f === 1) v += a; else if (f === 2) v += b; else if (f === 3) v += (a + b) >> 1;
      else if (f === 4) { const p = a + b - c, pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - c); v += pa <= pb && pa <= pc ? a : pb <= pc ? b : c; }
      px[y * stride + x] = v & 255;
    }
  }
  return {width, height, channels: ch, color, pixels: px};
}
const crcTable = Array.from({length: 256}, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1; return n >>> 0; });
function crc(b) { let c = ~0; for (const x of b) c = crcTable[(c ^ x) & 255] ^ (c >>> 8); return ~c >>> 0; }
function chunk(type, data) {
  const head = Buffer.alloc(8); head.writeUInt32BE(data.length, 0); head.write(type, 4, 'ascii');
  const tail = Buffer.alloc(4); tail.writeUInt32BE(crc(Buffer.concat([head.subarray(4), data])), 0);
  return Buffer.concat([head, data, tail]);
}
// Encode with the Up filter, which suits flat pixel art.
function encode({width, height, color, pixels}) {
  const ch = CHANNELS[color], stride = width * ch, raw = Buffer.alloc((stride + 1) * height);
  for (let y = 0; y < height; y++) {
    raw[y * (stride + 1)] = 2;
    for (let x = 0; x < stride; x++) raw[y * (stride + 1) + 1 + x] = (pixels[y * stride + x] - (y ? pixels[(y - 1) * stride + x] : 0)) & 255;
  }
  const ih = Buffer.alloc(13); ih.writeUInt32BE(width, 0); ih.writeUInt32BE(height, 4); ih[8] = 8; ih[9] = color;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ih), chunk('IDAT', zlib.deflateSync(raw, {level: 9})), chunk('IEND', Buffer.alloc(0))]);
}
// sRGB luminance, as an SVG luminance mask computes it.
const luminance = (r, g, b) => Math.round(.2125 * r + .7154 * g + .0721 * b);
module.exports = {decode, encode, luminance};
