/**
 * Scene scale and building dimensions (one unit is roughly one metre).
 */
import * as THREE from 'three';

import type { FacilityType } from '../../../types/api';

export const FLOOR_HEIGHT = 4;
export const BAY_WIDTH = 4;
/** A facade texture tile spans 4 bays x 2 floors. */
const TILE_W = BAY_WIDTH * 4;
const TILE_H = FLOOR_HEIGHT * 2;

/**
 * Box whose side UVs are scaled to world size so one facade tile always spans 4 bays x 2 floors,
 * regardless of the block's dimensions. Material groups: 0..1 = +x/-x, 2 = top, 3 = bottom,
 * 4..5 = +z/-z (THREE.BoxGeometry order).
 */
export function facadeBoxGeometry(w: number, h: number, d: number): THREE.BoxGeometry {
  const geometry = new THREE.BoxGeometry(w, h, d);
  const uv = geometry.getAttribute('uv') as THREE.BufferAttribute;
  const faceSize: [number, number][] = [
    [d / TILE_W, h / TILE_H],
    [d / TILE_W, h / TILE_H],
    [w / 16, d / 16],
    [w / 16, d / 16],
    [w / TILE_W, h / TILE_H],
    [w / TILE_W, h / TILE_H],
  ];
  for (let face = 0; face < 6; face += 1) {
    const [su, sv] = faceSize[face] ?? [1, 1];
    for (let v = 0; v < 4; v += 1) {
      const i = face * 4 + v;
      uv.setXY(i, uv.getX(i) * su, uv.getY(i) * sv);
    }
  }
  uv.needsUpdate = true;
  return geometry;
}

/** Approximate roof height per type, used to place labels above the building. */
export const BUILDING_HEIGHT: Record<FacilityType, number> = {
  regional_hospital: 52,
  district_hospital: 19,
  community_health_centre: 11,
  primary_clinic: 8,
  central_store: 14,
};
