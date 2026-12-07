/**
 * React contexts and hooks shared by the Digital Twin scene components.
 */
import { createContext, useContext, useEffect, type RefObject } from 'react';
import type * as THREE from 'three';

import type { FacadeStyle, SceneTextures } from './textures';

export interface SceneMaterials {
  facade: Record<FacadeStyle, THREE.MeshStandardMaterial>;
  roof: THREE.MeshStandardMaterial;
  concrete: THREE.MeshStandardMaterial;
  paving: THREE.MeshStandardMaterial;
  grass: THREE.MeshStandardMaterial;
  asphalt: THREE.MeshStandardMaterial;
  road: THREE.MeshStandardMaterial;
  roadClosed: THREE.MeshStandardMaterial;
  parking: THREE.MeshStandardMaterial;
  helipad: THREE.MeshStandardMaterial;
  solar: THREE.MeshStandardMaterial;
  metal: THREE.MeshStandardMaterial;
  white: THREE.MeshStandardMaterial;
  glass: THREE.MeshPhysicalMaterial;
  accent: THREE.MeshStandardMaterial;
  darkPanel: THREE.MeshStandardMaterial;
  trunk: THREE.MeshStandardMaterial;
  foliage: THREE.MeshStandardMaterial;
  water: THREE.MeshPhysicalMaterial;
  sand: THREE.MeshStandardMaterial;
  fields: THREE.MeshStandardMaterial[];
  vehicle: THREE.MeshStandardMaterial;
  barrier: THREE.MeshStandardMaterial;
}

export interface SceneAssets {
  textures: SceneTextures;
  materials: SceneMaterials;
}

export const AssetsContext = createContext<SceneAssets | null>(null);

/**
 * Stable DOM layer for drei <Html> labels. Without an explicit portal, Html re-targets from the
 * canvas parent to the event container after mount and loses its rendered content.
 */
export const LabelLayerContext = createContext<RefObject<HTMLDivElement | null> | null>(null);

export function useAssets(): SceneAssets {
  const value = useContext(AssetsContext);
  if (!value) throw new Error('useAssets must be used inside SceneAssetsProvider');
  return value;
}

/**
 * Disposes a memoised GPU resource (geometry, material) when it is replaced or unmounted.
 * Usage: `const geo = useDisposable(useMemo(() => new THREE.BoxGeometry(), []));`
 */
export function useDisposable<T extends { dispose: () => void }>(resource: T): T {
  useEffect(() => () => resource.dispose(), [resource]);
  return resource;
}
