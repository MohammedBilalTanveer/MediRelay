/**
 * One facility plot: paved site, parking, the building, a health ring and an accessible label.
 * The label is a real <button>, so every facility is reachable and selectable by keyboard.
 */
import { Html } from '@react-three/drei';
import { useFrame, useThree, type ThreeEvent } from '@react-three/fiber';
import { useContext, useEffect, useMemo, useRef, useState, type RefObject } from 'react';
import * as THREE from 'three';

import type { FacilityType } from '../../../types/api';
import {
  FACILITY_TYPE_LABEL,
  HEALTH_COLOR,
  HEALTH_LABEL,
  hashString,
  SITE_RADIUS,
  type HealthLevel,
} from '../layout';
import type { NetworkNode } from '../types';
import { FacilityBuilding } from './buildings';
import { LabelLayerContext, useAssets, useDisposable } from './context';
import { ParkedCars } from './nature';
import { BUILDING_HEIGHT } from './scale';

function roundedRect(w: number, d: number, r: number): THREE.Shape {
  const s = new THREE.Shape();
  const x = -w / 2;
  const y = -d / 2;
  s.moveTo(x + r, y);
  s.lineTo(x + w - r, y);
  s.quadraticCurveTo(x + w, y, x + w, y + r);
  s.lineTo(x + w, y + d - r);
  s.quadraticCurveTo(x + w, y + d, x + w - r, y + d);
  s.lineTo(x + r, y + d);
  s.quadraticCurveTo(x, y + d, x, y + d - r);
  s.lineTo(x, y + r);
  s.quadraticCurveTo(x, y, x + r, y);
  return s;
}

/** Flat rounded-square band (outer minus inner) used for campus boundary outlines. */
function outlineGeometry(inner: number, outer: number, r: number): THREE.ShapeGeometry {
  const shape = roundedRect(outer, outer, r + (outer - inner) / 2);
  shape.holes.push(roundedRect(inner, inner, r));
  return new THREE.ShapeGeometry(shape, 8);
}

/** Parking lot placement per facility type (local coordinates, front = +z). */
const PARKING: Record<
  FacilityType,
  { origin: [number, number, number]; rotation: number; columns: number }[]
> = {
  regional_hospital: [
    { origin: [-22, 0, 30], rotation: 0, columns: 10 },
    { origin: [20, 0, 32], rotation: 0, columns: 7 },
  ],
  district_hospital: [{ origin: [12, 0, 19], rotation: 0, columns: 7 }],
  community_health_centre: [{ origin: [-6, 0, 14.5], rotation: 0, columns: 6 }],
  primary_clinic: [{ origin: [0, 0, 12.5], rotation: 0, columns: 4 }],
  central_store: [{ origin: [-15, 0, 24], rotation: 0, columns: 5 }],
};

const LABEL_STYLE = { pointerEvents: 'auto' } as const;
const LABEL_Z_RANGE: [number, number] = [20, 0];

interface SiteProps {
  node: NetworkNode;
  position: { x: number; z: number };
  health: HealthLevel;
  selected: boolean;
  animate: boolean;
  onSelect: (id: string) => void;
}

export function FacilitySite({ node, position, health, selected, animate, onSelect }: SiteProps) {
  const { materials } = useAssets();
  const labelLayer = useContext(LabelLayerContext);
  const type = node.facility.facility_type;
  const radius = SITE_RADIUS[type];
  const [hovered, setHovered] = useState(false);
  const seed = hashString(node.facility.code);
  const padGeo = useDisposable(
    useMemo(() => {
      const g = new THREE.ShapeGeometry(roundedRect(radius * 1.85, radius * 1.85, 5), 6);
      // Paving texture in world units (one tile = 4 m).
      const uv = g.getAttribute('uv') as THREE.BufferAttribute;
      const pos = g.getAttribute('position') as THREE.BufferAttribute;
      for (let i = 0; i < uv.count; i += 1) uv.setXY(i, pos.getX(i) / 4, pos.getY(i) / 4);
      uv.needsUpdate = true;
      return g;
    }, [radius]),
  );
  // Campus boundary tinted by health: a thin outline hugging the paved plot, so it reads as the
  // facility's own grounds rather than a ring road.
  const plot = radius * 1.85;
  const ringGeo = useDisposable(useMemo(() => outlineGeometry(plot + 2.2, plot + 4.2, 7), [plot]));
  const selectGeo = useDisposable(useMemo(() => outlineGeometry(plot + 6.4, plot + 8, 9), [plot]));
  // Ring materials are declared in JSX (R3F disposes them); opacity is driven through a ref so the
  // pulse can animate without re-rendering React.
  const ringMat = useRef<THREE.MeshBasicMaterial>(null);

  // Subtle pulse for critical facilities only — conveys urgency, disabled for reduced motion.
  const pulse = animate && health === 'critical';
  const invalidate = useThree((state) => state.invalidate);
  useEffect(() => {
    if (ringMat.current) ringMat.current.opacity = hovered || selected ? 0.95 : 0.78;
    invalidate();
  }, [hovered, selected, pulse, invalidate]);
  useFrame(({ clock }) => {
    if (!pulse || !ringMat.current) return;
    ringMat.current.opacity = 0.5 + 0.35 * (0.5 + 0.5 * Math.sin(clock.getElapsedTime() * 2.4));
  });

  useEffect(() => {
    if (!hovered) return undefined;
    document.body.style.cursor = 'pointer';
    return () => {
      document.body.style.cursor = '';
    };
  }, [hovered]);

  const handleClick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    onSelect(node.facility.id);
  };
  const closed = node.facility.status !== 'active';
  const parking = PARKING[type];
  const rotationY = ((seed % 7) - 3) * 0.06; // slight, stable orientation variety

  return (
    <group position={[position.x, 0, position.z]}>
      <group
        rotation={[0, rotationY, 0]}
        onClick={handleClick}
        onPointerOver={(e) => {
          e.stopPropagation();
          setHovered(true);
        }}
        onPointerOut={() => setHovered(false)}
      >
        <mesh
          geometry={padGeo}
          material={materials.paving}
          rotation={[-Math.PI / 2, 0, 0]}
          position={[0, 0.16, 0]}
          receiveShadow
        />
        <FacilityBuilding type={type} />
        {parking.map((lot, i) => (
          <ParkedCars
            key={i}
            origin={[lot.origin[0], 0.16, lot.origin[2]]}
            rotation={lot.rotation}
            columns={lot.columns}
            rows={2}
            seed={seed + i}
            occupancy={closed ? 0.12 : 0.72}
          />
        ))}
      </group>
      <mesh
        geometry={ringGeo}
        rotation={[-Math.PI / 2, 0, rotationY]}
        position={[0, 0.3, 0]}
        renderOrder={3}
      >
        <meshBasicMaterial
          ref={ringMat}
          color={HEALTH_COLOR[health]}
          transparent
          opacity={0.78}
          depthWrite={false}
        />
      </mesh>
      {selected ? (
        <mesh
          geometry={selectGeo}
          rotation={[-Math.PI / 2, 0, rotationY]}
          position={[0, 0.3, 0]}
          renderOrder={3}
        >
          <meshBasicMaterial color="#ffffff" transparent opacity={0.95} depthWrite={false} />
        </mesh>
      ) : null}
      <Html
        position={[0, BUILDING_HEIGHT[type] + 7, 0]}
        center
        zIndexRange={LABEL_Z_RANGE}
        style={LABEL_STYLE}
        portal={labelLayer ? (labelLayer as RefObject<HTMLElement>) : undefined}
      >
        <button
          type="button"
          onClick={() => onSelect(node.facility.id)}
          aria-pressed={selected}
          className={`relative flex items-center gap-1.5 whitespace-nowrap rounded-md border px-2 py-1 text-xs font-medium shadow-sm transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary ${
            selected
              ? 'border-sidebar bg-sidebar text-white'
              : 'border-line bg-white/95 text-ink hover:bg-white'
          }`}
        >
          <span
            aria-hidden="true"
            className="inline-block h-2.5 w-2.5 rounded-full ring-1 ring-white/70"
            style={{ backgroundColor: HEALTH_COLOR[health] }}
          />
          <span className="tabular">{node.facility.code}</span>
          {closed ? <span className="font-normal opacity-80">· closed</span> : null}
          {/* Name from content (no aria-label) so it always contains the visible code. */}
          <span className="sr-only">
            , {node.facility.name}, {FACILITY_TYPE_LABEL[type]}: {HEALTH_LABEL[health]}
          </span>
        </button>
      </Html>
    </group>
  );
}
