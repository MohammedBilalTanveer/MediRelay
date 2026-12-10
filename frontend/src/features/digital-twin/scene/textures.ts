/**
 * Procedural canvas textures for the Digital Twin (no image assets, nothing downloaded).
 *
 * Every texture is generated deterministically at runtime from a seeded PRNG, so the scene looks
 * identical on every load and the repository stays tiny (docs/ASSETS.md).
 */
import * as THREE from 'three';

import { seededRandom } from '../layout';

type Painter = (ctx: CanvasRenderingContext2D, size: number, rand: () => number) => void;

function canvasTexture(size: number, seed: number, paint: Painter, srgb = true): THREE.Texture {
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (ctx) paint(ctx, size, seededRandom(seed));
  const texture = new THREE.CanvasTexture(canvas);
  texture.wrapS = THREE.RepeatWrapping;
  texture.wrapT = THREE.RepeatWrapping;
  texture.anisotropy = 8;
  if (srgb) texture.colorSpace = THREE.SRGBColorSpace;
  texture.needsUpdate = true;
  return texture;
}

function speckle(
  ctx: CanvasRenderingContext2D,
  size: number,
  rand: () => number,
  count: number,
  palette: string[],
  maxR: number,
) {
  for (let i = 0; i < count; i += 1) {
    ctx.fillStyle = palette[Math.floor(rand() * palette.length)] ?? '#000';
    ctx.globalAlpha = 0.15 + rand() * 0.35;
    const r = 0.5 + rand() * maxR;
    ctx.fillRect(rand() * size, rand() * size, r, r);
  }
  ctx.globalAlpha = 1;
}

/** Window glass with a subtle sky-reflection gradient and occasional interior variation. */
function paintGlass(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  rand: () => number,
) {
  const g = ctx.createLinearGradient(x, y, x + w * 0.4, y + h);
  const lit = rand();
  g.addColorStop(0, lit > 0.85 ? '#8aa3b0' : '#6f8796');
  g.addColorStop(0.55, '#3c5263');
  g.addColorStop(1, lit > 0.7 ? '#4b6170' : '#2c3d4a');
  ctx.fillStyle = g;
  ctx.fillRect(x, y, w, h);
  // Blinds / interior hints.
  if (lit > 0.55) {
    ctx.fillStyle = 'rgba(214, 222, 226, 0.18)';
    ctx.fillRect(x, y, w, h * (0.2 + rand() * 0.4));
  }
}

export type FacadeStyle = 'ribbon' | 'punched' | 'curtain' | 'warehouse' | 'office';

type Ctx = CanvasRenderingContext2D;
type Rand = () => number;

function paintWarehouse(ctx: Ctx, size: number, rand: Rand): void {
  ctx.fillStyle = '#b9c0c4';
  ctx.fillRect(0, 0, size, size);
  for (let x = 0; x < size; x += 8) {
    ctx.fillStyle = x % 16 === 0 ? '#a5adb2' : '#c9cfd2';
    ctx.fillRect(x, 0, 4, size);
  }
  speckle(ctx, size, rand, 900, ['#8f979c', '#d6dadc'], 2);
}

/** One floor of a facade: `y0` is the floor's top, `bayW` and `floorH` the tile cell size. */
interface FloorCell {
  size: number;
  y0: number;
  bayW: number;
  floorH: number;
}

function paintCurtainFloor(ctx: Ctx, { size, y0, bayW, floorH }: FloorCell, rand: Rand): void {
  for (let b = 0; b < 4; b += 1) {
    paintGlass(ctx, b * bayW + 3, y0 + 4, bayW - 6, floorH - 12, rand);
  }
  ctx.fillStyle = '#8c979d';
  for (let b = 0; b <= 4; b += 1) ctx.fillRect(b * bayW - 3, y0, 6, floorH);
  ctx.fillRect(0, y0 + floorH - 10, size, 8);
}

function paintRibbonFloor(ctx: Ctx, { size, y0, bayW, floorH }: FloorCell, rand: Rand): void {
  const top = y0 + floorH * 0.28;
  const h = floorH * 0.46;
  for (let b = 0; b < 4; b += 1) paintGlass(ctx, b * bayW, top, bayW, h, rand);
  ctx.fillStyle = '#7d878c';
  for (let b = 0; b <= 8; b += 1) ctx.fillRect((b * size) / 8 - 1.5, top, 3, h);
  ctx.fillStyle = 'rgba(255,255,255,0.35)';
  ctx.fillRect(0, top + h, size, 3); // sill highlight
}

/** Punched windows in rendered masonry. */
function paintPunchedFloor(ctx: Ctx, { y0, bayW, floorH }: FloorCell, rand: Rand): void {
  for (let b = 0; b < 4; b += 1) {
    const wx = b * bayW + bayW * 0.22;
    const wy = y0 + floorH * 0.24;
    const ww = bayW * 0.56;
    const wh = floorH * 0.5;
    ctx.fillStyle = '#9d978b';
    ctx.fillRect(wx - 3, wy - 3, ww + 6, wh + 8);
    paintGlass(ctx, wx, wy, ww, wh, rand);
    ctx.fillStyle = '#e9e6de';
    ctx.fillRect(wx + ww / 2 - 1.5, wy, 3, wh);
  }
}

type GlazedStyle = Exclude<FacadeStyle, 'warehouse'>;

const FACADE_BASE: Record<GlazedStyle, string> = {
  punched: '#d9d2c5',
  office: '#cfd5d8',
  ribbon: '#e4e6e3',
  curtain: '#e4e6e3',
};

const FLOOR_PAINTERS: Record<GlazedStyle, (ctx: Ctx, cell: FloorCell, rand: Rand) => void> = {
  curtain: paintCurtainFloor,
  ribbon: paintRibbonFloor,
  office: paintRibbonFloor,
  punched: paintPunchedFloor,
};

/**
 * One texture tile = 4 bays x 2 floors, so window variation does not repeat every bay.
 * Repeat it by (bays / 4, floors / 2) on a facade plane.
 */
export function facadeTexture(style: FacadeStyle, seed = 7): THREE.Texture {
  return canvasTexture(512, seed, (ctx, size, rand) => {
    if (style === 'warehouse') {
      paintWarehouse(ctx, size, rand);
      return;
    }
    ctx.fillStyle = FACADE_BASE[style];
    ctx.fillRect(0, 0, size, size);
    speckle(ctx, size, rand, 1400, ['#c6c9c4', '#f1f2ee', '#b9bcb6'], 2);
    for (let f = 0; f < 2; f += 1) {
      const cell: FloorCell = { size, y0: f * (size / 2), bayW: size / 4, floorH: size / 2 };
      // Floor slab line.
      ctx.fillStyle = 'rgba(120, 128, 130, 0.35)';
      ctx.fillRect(0, cell.y0 + cell.floorH - 6, size, 3);
      FLOOR_PAINTERS[style](ctx, cell, rand);
    }
  });
}

/** Muted grass with soil and dry patches; tiles seamlessly at low frequency. */
export function grassTexture(): THREE.Texture {
  return canvasTexture(512, 11, (ctx, size, rand) => {
    ctx.fillStyle = '#718a5c';
    ctx.fillRect(0, 0, size, size);
    for (let i = 0; i < 90; i += 1) {
      const x = rand() * size;
      const y = rand() * size;
      const r = 20 + rand() * 60;
      const g = ctx.createRadialGradient(x, y, 0, x, y, r);
      const tone =
        ['#7d9465', '#687f56', '#86916a', '#647a54'][Math.floor(rand() * 4)] ?? '#718a5c';
      g.addColorStop(0, tone);
      g.addColorStop(1, 'rgba(113,138,92,0)');
      ctx.fillStyle = g;
      ctx.fillRect(x - r, y - r, r * 2, r * 2);
    }
    speckle(ctx, size, rand, 9000, ['#58694a', '#8a9a72', '#647453', '#96a07a'], 1.6);
  });
}

export function asphaltTexture(): THREE.Texture {
  return canvasTexture(256, 23, (ctx, size, rand) => {
    ctx.fillStyle = '#4a4f53';
    ctx.fillRect(0, 0, size, size);
    speckle(ctx, size, rand, 6000, ['#3b4044', '#5a5f62', '#666b6e', '#33383b'], 1.4);
  });
}

/** Road surface along U (length) with centre dashes and edge lines; V spans the width. */
export function roadMarkingTexture(closed: boolean): THREE.Texture {
  return canvasTexture(256, closed ? 29 : 31, (ctx, size, rand) => {
    ctx.fillStyle = closed ? '#55585a' : '#474c50';
    ctx.fillRect(0, 0, size, size);
    speckle(ctx, size, rand, 3500, ['#3a3f42', '#5e6366', '#696e71'], 1.3);
    ctx.fillStyle = closed ? 'rgba(181, 71, 71, 0.75)' : 'rgba(236, 232, 214, 0.85)';
    // Edge lines (v = 0.08 and 0.92).
    ctx.fillRect(0, size * 0.07, size, size * 0.025);
    ctx.fillRect(0, size * 0.905, size, size * 0.025);
    if (closed) {
      // Diagonal hatching marks a closed route.
      ctx.strokeStyle = 'rgba(214, 196, 120, 0.55)';
      ctx.lineWidth = 10;
      for (let x = -size; x < size * 2; x += 48) {
        ctx.beginPath();
        ctx.moveTo(x, size * 0.15);
        ctx.lineTo(x + size * 0.7, size * 0.85);
        ctx.stroke();
      }
    } else {
      ctx.fillStyle = 'rgba(232, 214, 140, 0.9)';
      ctx.fillRect(0, size * 0.485, size * 0.55, size * 0.03);
    }
  });
}

export function concreteTexture(): THREE.Texture {
  return canvasTexture(256, 37, (ctx, size, rand) => {
    ctx.fillStyle = '#b8bbb7';
    ctx.fillRect(0, 0, size, size);
    speckle(ctx, size, rand, 5000, ['#a7aaa6', '#c8cbc6', '#9c9f9b'], 1.5);
    ctx.strokeStyle = 'rgba(110, 114, 112, 0.45)';
    ctx.lineWidth = 2;
    ctx.strokeRect(1, 1, size - 2, size - 2); // paving joints
  });
}

export function roofTexture(): THREE.Texture {
  return canvasTexture(256, 41, (ctx, size, rand) => {
    ctx.fillStyle = '#9da3a5';
    ctx.fillRect(0, 0, size, size);
    speckle(ctx, size, rand, 7000, ['#8b9194', '#b0b5b7', '#7d8386'], 1.6);
    ctx.strokeStyle = 'rgba(120,126,129,0.5)';
    ctx.lineWidth = 1.5;
    for (let x = 0; x < size; x += 64) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, size);
      ctx.stroke();
    }
  });
}

/** Parking bays: stall lines across V, repeated along U. */
export function parkingTexture(): THREE.Texture {
  return canvasTexture(256, 43, (ctx, size, rand) => {
    ctx.fillStyle = '#4d5256';
    ctx.fillRect(0, 0, size, size);
    speckle(ctx, size, rand, 3000, ['#3e4346', '#5c6164'], 1.3);
    ctx.fillStyle = 'rgba(235, 235, 228, 0.85)';
    for (let x = 0; x <= size; x += size / 4) {
      ctx.fillRect(x - 2, 0, 4, size * 0.42);
      ctx.fillRect(x - 2, size * 0.58, 4, size * 0.42);
    }
  });
}

/** Rooftop helipad: concrete square, circle and H (internationally standard marking). */
export function helipadTexture(): THREE.Texture {
  return canvasTexture(256, 47, (ctx, size) => {
    ctx.fillStyle = '#5b6266';
    ctx.fillRect(0, 0, size, size);
    ctx.strokeStyle = '#e8e6dd';
    ctx.lineWidth = 10;
    ctx.beginPath();
    ctx.arc(size / 2, size / 2, size * 0.38, 0, Math.PI * 2);
    ctx.stroke();
    ctx.fillStyle = '#e8e6dd';
    const s = size;
    ctx.fillRect(s * 0.36, s * 0.3, s * 0.07, s * 0.4);
    ctx.fillRect(s * 0.57, s * 0.3, s * 0.07, s * 0.4);
    ctx.fillRect(s * 0.36, s * 0.47, s * 0.28, s * 0.06);
  });
}

export function fieldTexture(seed: number): THREE.Texture {
  return canvasTexture(256, seed, (ctx, size, rand) => {
    const tones = ['#9a9a6e', '#8a9567', '#a39a72', '#7f8d62'];
    ctx.fillStyle = tones[seed % tones.length] ?? '#8a9567';
    ctx.fillRect(0, 0, size, size);
    ctx.fillStyle = 'rgba(70, 80, 50, 0.22)';
    for (let y = 0; y < size; y += 8) ctx.fillRect(0, y, size, 3);
    speckle(ctx, size, rand, 2500, ['#6f7a52', '#b2ab82'], 1.3);
  });
}

export function solarTexture(): THREE.Texture {
  return canvasTexture(128, 53, (ctx, size) => {
    ctx.fillStyle = '#1f2d3d';
    ctx.fillRect(0, 0, size, size);
    ctx.strokeStyle = '#7b8a99';
    ctx.lineWidth = 1;
    for (let i = 0; i <= size; i += size / 6) {
      ctx.beginPath();
      ctx.moveTo(i, 0);
      ctx.lineTo(i, size);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, i);
      ctx.lineTo(size, i);
      ctx.stroke();
    }
  });
}

export interface SceneTextures {
  grass: THREE.Texture;
  asphalt: THREE.Texture;
  road: THREE.Texture;
  roadClosed: THREE.Texture;
  concrete: THREE.Texture;
  roof: THREE.Texture;
  parking: THREE.Texture;
  helipad: THREE.Texture;
  solar: THREE.Texture;
  facade: Record<FacadeStyle, THREE.Texture>;
  fields: THREE.Texture[];
}

export function createSceneTextures(): SceneTextures {
  return {
    grass: grassTexture(),
    asphalt: asphaltTexture(),
    road: roadMarkingTexture(false),
    roadClosed: roadMarkingTexture(true),
    concrete: concreteTexture(),
    roof: roofTexture(),
    parking: parkingTexture(),
    helipad: helipadTexture(),
    solar: solarTexture(),
    facade: {
      ribbon: facadeTexture('ribbon', 61),
      punched: facadeTexture('punched', 67),
      curtain: facadeTexture('curtain', 71),
      warehouse: facadeTexture('warehouse', 73),
      office: facadeTexture('office', 79),
    },
    fields: [fieldTexture(83), fieldTexture(89), fieldTexture(97), fieldTexture(101)],
  };
}

export function disposeSceneTextures(t: SceneTextures): void {
  for (const tex of [
    t.grass,
    t.asphalt,
    t.road,
    t.roadClosed,
    t.concrete,
    t.roof,
    t.parking,
    t.helipad,
    t.solar,
    ...Object.values(t.facade),
    ...t.fields,
  ]) {
    tex.dispose();
  }
}
