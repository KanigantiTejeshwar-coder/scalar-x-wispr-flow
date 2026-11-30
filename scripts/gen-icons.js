// Run with: node scripts/gen-icons.js
const { createCanvas } = require('canvas');
const fs = require('fs');
const path = require('path');

function makeIcon(size) {
  const canvas = createCanvas(size, size);
  const ctx = canvas.getContext('2d');
  // Background
  ctx.fillStyle = '#1a1a2e';
  ctx.fillRect(0, 0, size, size);
  // Circle
  ctx.beginPath();
  ctx.arc(size/2, size/2, size*0.4, 0, Math.PI*2);
  ctx.fillStyle = '#4466ff';
  ctx.fill();
  // Mic shape
  ctx.fillStyle = '#fff';
  const r = size * 0.1;
  const cx = size/2, cy = size/2;
  ctx.beginPath();
  ctx.roundRect(cx-r*0.7, cy-r*1.4, r*1.4, r*2.4, r*0.5);
  ctx.fill();
  return canvas.toBuffer('image/png');
}

const dir = path.join(__dirname, '../public/icons');
fs.mkdirSync(dir, { recursive: true });
fs.writeFileSync(path.join(dir, 'icon-192.png'), makeIcon(192));
fs.writeFileSync(path.join(dir, 'icon-512.png'), makeIcon(512));
console.log('Icons generated!');
