/**
 * Shared, explicitly disposed GPU resources for the Digital Twin scene.
 *
 * Textures and materials are created once per mounted scene and shared by every building, so the
 * whole network renders with a handful of materials (few state changes, low memory). Everything is
 * disposed when the scene unmounts (Final plan §10.4).
 */
import { useEffect, useMemo, type ReactNode } from 'react';
import * as THREE from 'three';

import { AssetsContext, type SceneMaterials } from './context';
import {
  createSceneTextures,
  disposeSceneTextures,
  type FacadeStyle,
  type SceneTextures,
} from './textures';

function repeat(texture: THREE.Texture, x: number, y: number): THREE.Texture {
  const t = texture.clone();
  t.repeat.set(x, y);
  t.needsUpdate = true;
  return t;
}

function createMaterials(t: SceneTextures): { materials: SceneMaterials; owned: THREE.Texture[] } {
  const grass = repeat(t.grass, 56, 56); // the ground plane grew with campus spacing
  const paving = repeat(t.concrete, 1, 1);
  const owned = [grass, paving];
  const std = (params: THREE.MeshStandardMaterialParameters) =>
    new THREE.MeshStandardMaterial(params);
  const facade = (style: FacadeStyle, roughness: number, metalness: number) =>
    std({ map: t.facade[style], roughness, metalness, envMapIntensity: 0.9 });
  const materials: SceneMaterials = {
    facade: {
      ribbon: facade('ribbon', 0.5, 0.08),
      punched: facade('punched', 0.7, 0.02),
      curtain: facade('curtain', 0.22, 0.4),
      warehouse: facade('warehouse', 0.45, 0.45),
      office: facade('office', 0.45, 0.12),
    },
    roof: std({ map: t.roof, roughness: 0.92, metalness: 0.02 }),
    concrete: std({ color: '#c9ccc8', roughness: 0.85 }),
    paving: std({ map: paving, roughness: 0.88 }),
    grass: std({ map: grass, roughness: 1 }),
    asphalt: std({ map: t.asphalt, roughness: 0.95 }),
    road: std({ map: t.road, roughness: 0.92 }),
    roadClosed: std({ map: t.roadClosed, roughness: 0.92 }),
    parking: std({ map: t.parking, roughness: 0.93 }),
    helipad: std({ map: t.helipad, roughness: 0.85 }),
    solar: std({ map: t.solar, roughness: 0.25, metalness: 0.5 }),
    metal: std({ color: '#98a2a7', roughness: 0.38, metalness: 0.65 }),
    white: std({ color: '#e8eae6', roughness: 0.6 }),
    glass: new THREE.MeshPhysicalMaterial({
      color: '#59727f',
      roughness: 0.06,
      metalness: 0.15,
      envMapIntensity: 1.4,
      transparent: true,
      opacity: 0.82,
    }),
    accent: std({ color: '#548c88', roughness: 0.5, metalness: 0.1 }),
    darkPanel: std({ color: '#596166', roughness: 0.55, metalness: 0.35 }),
    trunk: std({ color: '#5a4a3b', roughness: 0.95 }),
    foliage: std({ color: '#ffffff', roughness: 0.9, flatShading: true }),
    water: new THREE.MeshPhysicalMaterial({
      color: '#4d6c79',
      roughness: 0.08,
      metalness: 0.05,
      envMapIntensity: 1.6,
      clearcoat: 0.6,
      clearcoatRoughness: 0.15,
    }),
    sand: std({ color: '#b5ab8f', roughness: 0.95 }),
    fields: t.fields.map((map) => std({ map, roughness: 1 })),
    vehicle: std({ color: '#ffffff', roughness: 0.35, metalness: 0.45 }),
    barrier: std({ color: '#b54747', roughness: 0.6 }),
  };
  return { materials, owned };
}

function disposeMaterials(m: SceneMaterials): void {
  const all: THREE.Material[] = [...Object.values(m.facade), ...m.fields];
  for (const [key, value] of Object.entries(m)) {
    if (key !== 'facade' && key !== 'fields') all.push(value as THREE.Material);
  }
  for (const material of all) material.dispose();
}

export function SceneAssetsProvider({ children }: { children: ReactNode }) {
  const bundle = useMemo(() => {
    const textures = createSceneTextures();
    const { materials, owned } = createMaterials(textures);
    return { textures, materials, owned };
  }, []);
  useEffect(
    () => () => {
      disposeMaterials(bundle.materials);
      disposeSceneTextures(bundle.textures);
      for (const t of bundle.owned) t.dispose();
    },
    [bundle],
  );
  const value = useMemo(
    () => ({ textures: bundle.textures, materials: bundle.materials }),
    [bundle],
  );
  return <AssetsContext.Provider value={value}>{children}</AssetsContext.Provider>;
}
