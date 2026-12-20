// Package the approved bitmap unchanged and derive small cropped PNG treatments
// from its exact pixels (luminance becomes opacity), without redrawing anything.
// Each variant used to embed the whole 200 KB original; crops keep Pi loads light.
const fs = require('node:fs');
const path = require('node:path');
const {decode, encode, luminance} = require('./png.cjs');
const dir = path.resolve(__dirname, '../dist/brand');
const src = decode(fs.readFileSync(path.join(dir, 'antivium-approved.png')));
if (src.width !== 2172 || src.height !== 724) throw new Error('Unexpected approved art dimensions; review crop coordinates');
const VARIANTS = {
  'logo-white-transparent': {box: [291, 201, 1618, 295], ink: 255},
  'logo-black-transparent': {box: [291, 201, 1618, 295], ink: 0},
  'wordmark-black': {box: [603, 268, 1304, 168], ink: 0},
  'app-icon': {box: [256, 188, 320, 320], opaque: true} // white ant on black, as in the original
};
function variant({box: [x0, y0, w, h], ink, opaque}) {
  const ch = opaque ? 1 : 2, pixels = Buffer.alloc(w * h * ch);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const i = ((y0 + y) * src.width + x0 + x) * src.channels, l = luminance(src.pixels[i], src.pixels[i + 1], src.pixels[i + 2]);
    if (opaque) pixels[y * w + x] = l; else { pixels[(y * w + x) * 2] = ink; pixels[(y * w + x) * 2 + 1] = l; }
  }
  return encode({width: w, height: h, color: opaque ? 0 : 4, pixels});
}
if (require.main === module) for (const [name, spec] of Object.entries(VARIANTS)) fs.writeFileSync(path.join(dir, name + '.png'), variant(spec));
module.exports = {VARIANTS, src};
