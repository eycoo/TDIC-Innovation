// The source renders use orthographic cameras. A point (along, across, height)
// projects to (along + across, base + along * run + across * cross - height).
const line = { base: 670, run: -0.425, cross: 0.45 };
const gate = { base: 720, run: -0.5, cross: 0.5 };
const zone = { base: 86, run: 0.445, cross: -0.475 };

function floor(ctx, camera) {
  ctx.save();
  ctx.transform(1, camera.run, 1, camera.cross, 0, camera.base);
}

function upright(ctx, camera, along) {
  ctx.save();
  ctx.transform(1, camera.cross, 0, -1, along, camera.base + camera.run * along);
}

function ease(t) {
  t = Math.min(1, Math.max(0, t));
  return t * t * (3 - 2 * t);
}

// The upper 1344 × 756 of each atlas is the empty fixture. Below it are
// shadowed bodies, their light-only exposures and the near faces of the arches.
const shell = { x: 0, dx: -113, dy: -86, w: 240, h: 160, lightX: 248, length: 81, side: 29, roof: 59 };
const accepted = { x: 0, dx: -90, dy: -65, w: 192, h: 140, lightX: 200, length: 61, side: 23, roof: 45 };
const stopped = { x: 400, dx: -112, dy: -94, w: 240, h: 168, lightX: 648, length: 74, side: 28, roof: 63 };
const carrierA = { x: 0, dx: -212, dy: -184, w: 424, h: 292, lightX: 0, lightY: 1060, length: 146, side: -49, roof: 123 };
const carrierB = { ...carrierA, x: 432, dy: -199, lightX: 432 };

function vehicle(ctx, atlas, camera, model, along, alpha, scanner, strength) {
  const { dx, dy, w, h, length, side, roof } = model;
  const x = along + dx;
  const y = camera.base + camera.run * along + dy;
  ctx.globalAlpha = alpha;
  ctx.drawImage(atlas, model.x, 760, w, h, x, y, w, h);
  const distance = Math.abs(scanner - along) / length;
  if (distance < 1.15 && strength > 0) {
    // Intersect the light plane with the roof, falling hood and near body panel.
    const height = roof * (1 - 0.43 * ease((distance - 0.28) / 0.52));
    const half = length * 0.18;
    const level = camera.base + scanner * camera.run;
    const near = level + side * camera.cross;
    const far = level - side * camera.cross;
    const rise = camera.run * half;
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(scanner - side - half, far - height - rise);
    ctx.lineTo(scanner + side - half, near - height - rise);
    ctx.lineTo(scanner + side - half, near - rise);
    ctx.lineTo(scanner + side + half, near + rise);
    ctx.lineTo(scanner + side + half, near - height + rise);
    ctx.lineTo(scanner - side + half, far - height + rise);
    ctx.closePath();
    ctx.clip();
    ctx.globalAlpha = alpha * strength * ease((1.15 - distance) / 0.25);
    ctx.drawImage(atlas, model.lightX, model.lightY ?? 760, w, h, x, y, w, h);
    ctx.restore();
  }
  ctx.globalAlpha = 1;
}

function conveyor(camera, start, end, side, pitch) {
  const joints = new Path2D();
  for (let p = start - pitch; p < end; p += pitch) {
    joints.rect(p, -side, 1.9, 2 * side);
  }
  return (ctx, travel) => {
    floor(ctx, camera);
    ctx.beginPath();
    ctx.rect(start, -side, end - start, 2 * side);
    ctx.clip();
    ctx.translate(travel % pitch, 0);
    ctx.fillStyle = camera === line ? '#17202d99' : '#30394954';
    ctx.fill(joints);
    ctx.translate(2, 0);
    ctx.fillStyle = '#ffffff80';
    ctx.fill(joints);
    ctx.restore();
  };
}

const assemblyBelt = conveyor(line, 208, 1135, 54, 185 / 9);
const infeed = conveyor(gate, 238, 647, 64, 21);
const outfeed = conveyor(gate, 647, 1151, 64, 21);

function assembly(ctx, atlas, time) {
  const travel = time * 29;
  const pitch = 185;
  assemblyBelt(ctx, travel);
  const first = 305 + travel % pitch;
  for (let i = -1; i < 5; i++) {
    const u = first + i * pitch;
    const alpha = ease((u - 196) / 86) * ease((1150 - u) / 86);
    if (alpha) vehicle(ctx, atlas, line, shell, u, alpha, 701, 0.59);
  }

  // Fifteen fixed lamps sit on the vertical fascia, behind the three front posts.
  ctx.save();
  ctx.transform(1, line.run, 0, 1, 0, 734);
  for (let i = 0; i < 15; i++) {
    const x = 308 + 62.5 * i;
    const gap = (x - 54 - first) / pitch;
    const lit = 1 - ease((Math.abs(gap - Math.round(gap)) * pitch - 8) / 42);
    ctx.fillStyle = '#657484';
    ctx.fillRect(x - 7, -3, 14, 6);
    ctx.fillStyle = '#e0eaf0';
    ctx.fillRect(x - 6, -2, 12, 4);
    ctx.globalAlpha = lit;
    ctx.fillStyle = '#2363e5';
    ctx.fillRect(x - 6, -2, 12, 4);
    ctx.globalAlpha = 1;
  }
  ctx.restore();
  ctx.drawImage(atlas, 496, 760, 100, 192, 450, 358, 100, 192);
  ctx.drawImage(atlas, 604, 760, 104, 192, 700, 249, 104, 192);
  ctx.drawImage(atlas, 716, 760, 104, 192, 945, 140, 104, 192);
}

function inspection(ctx, atlas, time) {
  const travel = time * 35;
  const approach = ease((time + 0.15) / 1.55);
  infeed(ctx, 51 * approach);
  outfeed(ctx, travel);
  const heldAt = 321 + 51 * approach;
  vehicle(ctx, atlas, gate, stopped, heldAt, 1, heldAt + 65 * Math.sin(time * 1.9), 0.78);
  for (let i = 0; i < 4; i++) {
    const u = 662 + travel % 143 + 143 * i;
    const alpha = ease((u - 662) / 74) * ease((1158 - u) / 64);
    if (alpha) vehicle(ctx, atlas, gate, accepted, u, alpha, 684, 0.86);
  }

  upright(ctx, gate, 647);
  ctx.fillStyle = '#3ddf781f';
  ctx.fillRect(-70, 0, 139, 132);
  ctx.fillStyle = '#a7ffc26e';
  ctx.fillRect(-70, 60 + 56 * Math.cos(time * 1.73), 139, 5);
  ctx.restore();
  ctx.drawImage(atlas, 896, 760, 84, 216, 676, 246, 84, 216);

  upright(ctx, gate, 478);
  ctx.globalAlpha = 0.8 + 0.2 * Math.cos(3.2 * time);
  ctx.fillStyle = '#ff40361c';
  ctx.fillRect(-86, 59, 174, 26);
  ctx.fillStyle = '#fa343455';
  ctx.fillRect(-86, 67, 174, 10);
  ctx.fillStyle = '#fff1e8';
  ctx.fillRect(-86, 70, 174, 3);
  ctx.restore();
  ctx.drawImage(atlas, 988, 760, 40, 96, 544, 470, 40, 96);
}

function relief(ctx, atlas, time, frequency, selectionAge) {
  const pitch = 344;
  const travel = time * 34;
  const first = 480 + travel % (2 * pitch);
  const boundary = 960;
  const gap = (boundary - 130 - first) / pitch;
  const contact = 1 - ease((Math.abs(gap - Math.round(gap)) * pitch - 27) / 130);
  const response = 1 - ease(selectionAge / 0.95);
  const assistance = frequency * (0.26 + 0.74 * Math.max(contact, response));

  floor(ctx, zone);
  ctx.fillStyle = '#498ef9';
  ctx.globalAlpha = 0.14 + 0.29 * Math.max(assistance, response);
  ctx.fillRect(815, 113, 146, 83);
  ctx.globalAlpha = 0.54 + 0.46 * frequency;
  ctx.fillStyle = '#ff372524';
  ctx.fillRect(boundary - 24, -92, 48, 184);
  ctx.fillStyle = '#f34f39';
  ctx.fillRect(boundary - 5, -92, 10, 184);
  ctx.fillStyle = '#fff6df';
  ctx.fillRect(boundary - 2, -92, 4, 184);
  ctx.restore();

  const cartOffset = 33 - 63 * assistance - 12 * response * (1 - assistance);
  ctx.drawImage(atlas, 864, 760, 208, 208, 944 + cartOffset, 274 + zone.cross * cartOffset, 208, 208);

  // The A/B pair repeats only outside the exit and entrance fades, so the near
  // carrier always occludes the far carrier and the cart, even at the loop seam.
  for (let i = -2; i <= 1; i++) {
    const u = first + i * pitch;
    const alpha = ease((u - 242) / 85) * ease((1015 - u) / 85);
    if (alpha) {
      const scan = boundary - response * 165;
      vehicle(ctx, atlas, zone, i % 2 ? carrierB : carrierA, u, alpha, scan, 0.22 + Math.max(response, frequency) * 0.66);
    }
  }
  upright(ctx, zone, boundary);
  ctx.fillStyle = '#ff432b';
  ctx.globalAlpha = 0.04 + assistance * 0.12;
  ctx.fillRect(-92, 0, 184, 62);
  ctx.fillStyle = '#ffb690';
  ctx.globalAlpha = 0.22 + assistance * 0.5;
  ctx.fillRect(-92, 0, 184, 5);
  ctx.restore();

  floor(ctx, zone);
  ctx.fillStyle = '#2475e5';
  ctx.globalAlpha = 0.33 + 0.4 * response;
  ctx.fillRect(282, -57, 658, 5);
  ctx.fillStyle = '#a2dcff';
  for (let u = 282 + (travel * 3) % 165; u < 906; u += 165) {
    ctx.fillRect(u, -57, 34, 5);
  }
  ctx.restore();
}

export const scenes = {
  line: { width: 1230, height: 548, paint: assembly },
  gate: { width: 1270, height: 650, paint: inspection },
  zone: { width: 1260, height: 708, paint: relief },
};
