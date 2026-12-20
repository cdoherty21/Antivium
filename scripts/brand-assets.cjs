// Package the approved bitmap unchanged and derive SVG treatments without redrawing it.
const fs = require('node:fs');
const path = require('node:path');
const dir = path.resolve(__dirname, '../dist/brand');
const png = fs.readFileSync(path.join(dir, 'antivium-approved.png'));
const w = png.readUInt32BE(16), h = png.readUInt32BE(20);
if (w !== 2172 || h !== 724) throw new Error('Unexpected approved art dimensions; review crop coordinates');
const image = '<image width="'+w+'" height="'+h+'" image-rendering="pixelated" href="data:image/png;base64,'+png.toString('base64')+'"/>';
function render(name, viewBox, color, background) {
  const [x,y,width,height] = viewBox;
  const box = 'x="'+x+'" y="'+y+'" width="'+width+'" height="'+height+'"';
  fs.writeFileSync(path.join(dir,name+'.svg'), '<svg xmlns="http://www.w3.org/2000/svg" viewBox="'+viewBox.join(' ')+'" width="'+width+'" height="'+height+'"><defs><mask id="art" maskUnits="userSpaceOnUse" maskContentUnits="userSpaceOnUse" '+box+' style="mask-type:luminance"><g style="color-interpolation-filters:sRGB">'+image+'</g></mask></defs>'+(background ? '<rect '+box+' fill="'+background+'"/>' : '')+'<rect '+box+' fill="'+color+'" mask="url(#art)"/></svg>\n');
}
render('logo-white-transparent',[291,201,1618,295],'#fff');
render('logo-black-transparent',[291,201,1618,295],'#000');
render('wordmark-black',[603,268,1304,168],'#000');
render('app-icon',[256,188,320,320],'#fff','#000');
