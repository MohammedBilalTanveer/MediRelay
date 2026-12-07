/**
 * Procedural healthcare architecture (Final plan §10.2): recognisable, restrained buildings built
 * from a few shared materials. Each facility type has its own silhouette; scale is ~1 unit = 1 m
 * and every facility faces +z (south, towards the default camera).
 */
import { useMemo } from 'react';
import * as THREE from 'three';

import type { FacilityType } from '../../../types/api';
import { useAssets, useDisposable } from './context';
import { FLOOR_HEIGHT, facadeBoxGeometry } from './scale';
import type { FacadeStyle } from './textures';

type Vec3 = [number, number, number];

interface BlockProps {
  w: number;
  floors: number;
  d: number;
  /** Position of the block's base centre. */
  at: Vec3;
  style: FacadeStyle;
  parapet?: boolean;
}

/** A facade-textured building mass with a roof parapet. */
export function Block({ w, floors, d, at, style, parapet = true }: BlockProps) {
  const { materials } = useAssets();
  const h = floors * FLOOR_HEIGHT;
  const geometry = useDisposable(useMemo(() => facadeBoxGeometry(w, h, d), [w, h, d]));
  const facade = materials.facade[style];
  const material = useMemo(
    () => [facade, facade, materials.roof, materials.roof, facade, facade],
    [facade, materials.roof],
  );
  const [x, y, z] = at;
  return (
    <group position={[x, y, z]}>
      <mesh
        geometry={geometry}
        material={material}
        position={[0, h / 2, 0]}
        castShadow
        receiveShadow
      />
      {parapet ? <Parapet w={w} d={d} y={h} /> : null}
    </group>
  );
}

function Parapet({ w, d, y }: { w: number; d: number; y: number }) {
  const { materials } = useAssets();
  const t = 0.35;
  const ph = 0.9;
  return (
    <group position={[0, y + ph / 2, 0]}>
      <mesh material={materials.concrete} position={[0, 0, d / 2 - t / 2]} castShadow>
        <boxGeometry args={[w, ph, t]} />
      </mesh>
      <mesh material={materials.concrete} position={[0, 0, -d / 2 + t / 2]} castShadow>
        <boxGeometry args={[w, ph, t]} />
      </mesh>
      <mesh material={materials.concrete} position={[w / 2 - t / 2, 0, 0]} castShadow>
        <boxGeometry args={[t, ph, d]} />
      </mesh>
      <mesh material={materials.concrete} position={[-w / 2 + t / 2, 0, 0]} castShadow>
        <boxGeometry args={[t, ph, d]} />
      </mesh>
    </group>
  );
}

/** Air-handling units and fans on a flat roof. */
function RooftopPlant({ at, size = 1 }: { at: Vec3; size?: number }) {
  const { materials } = useAssets();
  const s = size;
  return (
    <group position={at}>
      <mesh material={materials.metal} position={[0, 1.1 * s, 0]} castShadow receiveShadow>
        <boxGeometry args={[6 * s, 2.2 * s, 3 * s]} />
      </mesh>
      <mesh material={materials.darkPanel} position={[0, 2.25 * s, 0]}>
        <boxGeometry args={[5.4 * s, 0.1, 2.4 * s]} />
      </mesh>
      {[-1.6, 1.6].map((dx) => (
        <mesh key={dx} material={materials.metal} position={[dx * s, 2.5 * s, 0]} castShadow>
          <cylinderGeometry args={[1 * s, 1 * s, 0.5 * s, 20]} />
        </mesh>
      ))}
      <mesh material={materials.metal} position={[4.6 * s, 0.8 * s, 0.4 * s]} castShadow>
        <boxGeometry args={[2.2 * s, 1.6 * s, 2.2 * s]} />
      </mesh>
    </group>
  );
}

/** Entrance canopy: slab on slender columns with a teal fascia. */
function Canopy({ at, w, d, h = 3.6 }: { at: Vec3; w: number; d: number; h?: number }) {
  const { materials } = useAssets();
  const cols: [number, number][] = [
    [-w / 2 + 0.6, d / 2 - 0.6],
    [w / 2 - 0.6, d / 2 - 0.6],
  ];
  return (
    <group position={at}>
      <mesh material={materials.white} position={[0, h, 0]} castShadow receiveShadow>
        <boxGeometry args={[w, 0.45, d]} />
      </mesh>
      <mesh material={materials.accent} position={[0, h + 0.05, d / 2 + 0.02]}>
        <boxGeometry args={[w, 0.55, 0.12]} />
      </mesh>
      {cols.map(([cx, cz]) => (
        <mesh key={`${cx}-${cz}`} material={materials.metal} position={[cx, h / 2, cz]} castShadow>
          <cylinderGeometry args={[0.22, 0.22, h, 12]} />
        </mesh>
      ))}
    </group>
  );
}

/** Rooftop helipad deck with perimeter safety rail. */
function Helipad({ at, size }: { at: Vec3; size: number }) {
  const { materials } = useAssets();
  return (
    <group position={at}>
      <mesh material={materials.helipad} position={[0, 2.2, 0]} castShadow receiveShadow>
        <boxGeometry args={[size, 0.4, size]} />
      </mesh>
      {[0, Math.PI / 2, Math.PI, -Math.PI / 2].map((r) => (
        <group key={`rail-${r}`} rotation={[0, r, 0]}>
          <mesh material={materials.metal} position={[0, 3.2, size / 2]}>
            <boxGeometry args={[size, 0.08, 0.08]} />
          </mesh>
        </group>
      ))}
      {[-1, 1].map((sx) =>
        [-1, 1].map((sz) => (
          <mesh
            key={`${sx}${sz}`}
            material={materials.metal}
            position={[(sx * size) / 2.4, 1, (sz * size) / 2.4]}
          >
            <boxGeometry args={[0.4, 2, 0.4]} />
          </mesh>
        )),
      )}
    </group>
  );
}

/** Rows of tilted photovoltaic panels. */
function SolarArray({ at, rows, cols }: { at: Vec3; rows: number; cols: number }) {
  const { materials } = useAssets();
  const panels: Vec3[] = [];
  for (let r = 0; r < rows; r += 1) {
    for (let c = 0; c < cols; c += 1) panels.push([c * 2.3, 0.7, r * 2.2]);
  }
  const offsetX = ((cols - 1) * 2.3) / 2;
  const offsetZ = ((rows - 1) * 2.2) / 2;
  return (
    <group position={at}>
      {panels.map(([x, y, z]) => (
        <mesh
          key={`${x}-${z}`}
          material={materials.solar}
          position={[x - offsetX, y, z - offsetZ]}
          rotation={[-0.45, 0, 0]}
          castShadow
        >
          <boxGeometry args={[2.1, 0.08, 1.5]} />
        </mesh>
      ))}
    </group>
  );
}

/** Gabled roof prism spanning `w` along x with ridge rise `rise` over depth `d`. */
function GableRoof({ at, w, d, rise }: { at: Vec3; w: number; d: number; rise: number }) {
  const { materials } = useAssets();
  const geometry = useDisposable(
    useMemo(() => {
      const shape = new THREE.Shape();
      shape.moveTo(-d / 2 - 0.5, 0);
      shape.lineTo(0, rise);
      shape.lineTo(d / 2 + 0.5, 0);
      shape.lineTo(-d / 2 - 0.5, 0);
      const g = new THREE.ExtrudeGeometry(shape, { depth: w + 1, bevelEnabled: false });
      g.translate(0, 0, -(w + 1) / 2);
      g.rotateY(Math.PI / 2);
      return g;
    }, [w, d, rise]),
  );
  return (
    <mesh geometry={geometry} material={materials.metal} position={at} castShadow receiveShadow />
  );
}

/** Pyramid/hipped roof with eaves for small single-storey buildings. */
function HipRoof({ at, w, d, rise }: { at: Vec3; w: number; d: number; rise: number }) {
  const { materials } = useAssets();
  const eave = 0.9;
  return (
    <mesh
      material={materials.darkPanel}
      position={[at[0], at[1] + rise / 2, at[2]]}
      rotation={[0, Math.PI / 4, 0]}
      scale={[(w + eave * 2) * Math.SQRT1_2, rise, (d + eave * 2) * Math.SQRT1_2]}
      castShadow
      receiveShadow
    >
      <coneGeometry args={[1, 1, 4, 1]} />
    </mesh>
  );
}

/** Glazed lobby / atrium volume. */
function GlassVolume({ at, w, h, d }: { at: Vec3; w: number; h: number; d: number }) {
  const { materials } = useAssets();
  return (
    <group position={at}>
      <mesh material={materials.glass} position={[0, h / 2, 0]} castShadow>
        <boxGeometry args={[w, h, d]} />
      </mesh>
      <mesh material={materials.white} position={[0, h + 0.2, 0]} castShadow>
        <boxGeometry args={[w + 0.6, 0.4, d + 0.6]} />
      </mesh>
    </group>
  );
}

export function Ambulance({ at, rotation = 0 }: { at: Vec3; rotation?: number }) {
  const { materials } = useAssets();
  return (
    <group position={at} rotation={[0, rotation, 0]}>
      <mesh material={materials.white} position={[0, 1.35, -0.4]} castShadow>
        <boxGeometry args={[2.1, 2.3, 4.2]} />
      </mesh>
      <mesh material={materials.white} position={[0, 0.95, 2.2]} castShadow>
        <boxGeometry args={[2, 1.5, 1.4]} />
      </mesh>
      <mesh material={materials.glass} position={[0, 1.35, 2.85]}>
        <boxGeometry args={[1.8, 0.6, 0.1]} />
      </mesh>
      <mesh material={materials.accent} position={[0, 1.1, -0.4]}>
        <boxGeometry args={[2.14, 0.35, 4.22]} />
      </mesh>
      <mesh material={materials.barrier} position={[0, 2.58, 1.5]}>
        <boxGeometry args={[1.2, 0.18, 0.3]} />
      </mesh>
    </group>
  );
}

/** Rigid delivery truck (cab + insulated box body). */
export function Truck({
  at,
  rotation = 0,
  shadows = true,
}: {
  at: Vec3;
  rotation?: number;
  /** Moving trucks must not cast shadows: the static shadow map is baked once. */
  shadows?: boolean;
}) {
  const { materials } = useAssets();
  return (
    <group position={at} rotation={[0, rotation, 0]}>
      <mesh material={materials.white} position={[0, 2, -1.2]} castShadow={shadows}>
        <boxGeometry args={[2.5, 3, 6.4]} />
      </mesh>
      <mesh material={materials.accent} position={[0, 1.4, 2.9]} castShadow={shadows}>
        <boxGeometry args={[2.4, 2.2, 1.9]} />
      </mesh>
      <mesh material={materials.glass} position={[0, 1.9, 3.86]}>
        <boxGeometry args={[2.1, 0.8, 0.06]} />
      </mesh>
      {[-1.15, 1.15].map((sx) =>
        [-3, 2.9].map((sz) => (
          <mesh
            key={`${sx}${sz}`}
            material={materials.darkPanel}
            position={[sx, 0.45, sz]}
            rotation={[0, 0, Math.PI / 2]}
          >
            <cylinderGeometry args={[0.45, 0.45, 0.35, 14]} />
          </mesh>
        )),
      )}
    </group>
  );
}

function RegionalHospital() {
  return (
    <group>
      <Block w={44} floors={3} d={26} at={[0, 0, 2]} style="ribbon" />
      <Block w={24} floors={9} d={16} at={[-5, 12, -1]} style="curtain" />
      <Block w={14} floors={5} d={30} at={[25, 0, -2]} style="ribbon" />
      <GlassVolume at={[-15, 0, 18.5]} w={11} h={9} d={7} />
      <Canopy at={[10, 0, 19]} w={14} d={8} />
      <Helipad at={[-5, 48, -1]} size={12} />
      <RooftopPlant at={[11, 12, -5]} />
      <RooftopPlant at={[25, 20, -9]} size={0.8} />
      <Ambulance at={[6, 0, 19.5]} rotation={Math.PI} />
      <Ambulance at={[13.5, 0, 19.5]} rotation={Math.PI} />
    </group>
  );
}

function DistrictHospital() {
  return (
    <group>
      <Block w={30} floors={4} d={14} at={[0, 0, -3]} style="ribbon" />
      <Block w={12} floors={3} d={18} at={[-9, 0, 13]} style="ribbon" />
      <Canopy at={[7, 0, 8]} w={12} d={7} />
      <RooftopPlant at={[6, 16, -4]} size={0.9} />
      <Ambulance at={[7, 0, 9]} rotation={Math.PI} />
    </group>
  );
}

function CommunityHealthCentre() {
  return (
    <group>
      <Block w={22} floors={2} d={13} at={[0, 0, -2]} style="punched" />
      <Block w={9} floors={1} d={9} at={[13.5, 0, 4]} style="office" />
      <SolarArray at={[-3, 8, -3]} rows={3} cols={6} />
      <Canopy at={[-3, 0, 6.5]} w={8} d={4.5} h={3.2} />
    </group>
  );
}

function PrimaryClinic() {
  return (
    <group>
      <Block w={14} floors={1} d={10} at={[0, 0, 0]} style="punched" parapet={false} />
      <HipRoof at={[0, 4, 0]} w={14} d={10} rise={3.2} />
      <Canopy at={[0, 0, 6.3]} w={5} d={2.8} h={2.9} />
    </group>
  );
}

function CentralStore() {
  const { materials } = useAssets();
  const doors = [-12, -6, 0, 6, 12];
  return (
    <group>
      <Block w={40} floors={2.5} d={24} at={[0, 0, -3]} style="warehouse" parapet={false} />
      <GableRoof at={[0, 10, -3]} w={40} d={24} rise={3} />
      <Block w={10} floors={2} d={9} at={[-15, 0, 13.5]} style="office" />
      {doors.map((x) => (
        <group key={x} position={[x + 4, 0, 9.05]}>
          <mesh material={materials.darkPanel} position={[0, 2.6, 0]}>
            <boxGeometry args={[3.4, 3.8, 0.15]} />
          </mesh>
          <mesh material={materials.concrete} position={[0, 0.6, 1.4]} receiveShadow castShadow>
            <boxGeometry args={[3.8, 1.2, 2.8]} />
          </mesh>
        </group>
      ))}
      <mesh material={materials.white} position={[8, 5.2, 10.6]} castShadow>
        <boxGeometry args={[28, 0.35, 3.2]} />
      </mesh>
      {/* Cold room with condenser units (cold-chain capable store). */}
      <mesh material={materials.white} position={[16, 3, -20]} castShadow receiveShadow>
        <boxGeometry args={[9, 6, 6]} />
      </mesh>
      {[-2.5, 0, 2.5].map((dx) => (
        <mesh key={dx} material={materials.metal} position={[16 + dx, 6.7, -20]} castShadow>
          <boxGeometry args={[2, 1.4, 2.4]} />
        </mesh>
      ))}
      <Truck at={[-2, 0, 16.5]} rotation={Math.PI} />
      <Truck at={[10, 0, 16.5]} rotation={Math.PI} />
    </group>
  );
}

export function FacilityBuilding({ type }: { type: FacilityType }) {
  switch (type) {
    case 'regional_hospital':
      return <RegionalHospital />;
    case 'district_hospital':
      return <DistrictHospital />;
    case 'community_health_centre':
      return <CommunityHealthCentre />;
    case 'primary_clinic':
      return <PrimaryClinic />;
    case 'central_store':
      return <CentralStore />;
  }
}
