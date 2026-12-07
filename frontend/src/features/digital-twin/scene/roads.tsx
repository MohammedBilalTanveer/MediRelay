/**
 * Road network and transfer overlays.
 *
 * Physical roads follow the sparse road network (`roadNetwork`). Logistics routes and active
 * transfers travel along it: each transfer is a coloured lane with direction chevrons; a
 * simulated-dispatched transfer also shows a moving truck (static when reduced motion is on).
 * Animation is used only because it conveys transfer status (Final plan §10.2).
 */
import { useFrame } from '@react-three/fiber';
import { useLayoutEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';

import { TRANSFER_COLOR, type RoadLink, type TransferVisual } from '../layout';
import type { NetworkTransfer } from '../types';
import { Truck } from './buildings';
import { useAssets, useDisposable } from './context';
import {
  cumulative,
  offsetPolyline,
  pointAt,
  ribbonGeometry,
  trimmedCurve,
  type SiteCircle,
  type XZ,
} from './geometry';

function Road({ points }: { points: XZ[] }) {
  const { materials } = useAssets();
  const surface = useDisposable(useMemo(() => ribbonGeometry(points, 6.5), [points]));
  const shoulder = useDisposable(useMemo(() => ribbonGeometry(points, 9.5), [points]));
  return (
    <group>
      <mesh geometry={shoulder} material={materials.sand} position={[0, 0.05, 0]} receiveShadow />
      <mesh geometry={surface} material={materials.road} position={[0, 0.1, 0]} receiveShadow />
    </group>
  );
}

export function Roads({ links, sites }: { links: RoadLink[]; sites: Map<string, SiteCircle> }) {
  return (
    <group>
      {links.map((link) => {
        const a = sites.get(link.aId);
        const b = sites.get(link.bId);
        if (!a || !b) return null;
        return <RoadBetween key={link.key} a={a} b={b} />;
      })}
    </group>
  );
}

function RoadBetween({ a, b }: { a: SiteCircle; b: SiteCircle }) {
  // Roads run into the paved plot, which covers their ends.
  const points = useMemo(() => trimmedCurve(a, b, a.r * 0.6, b.r * 0.6), [a, b]);
  return <Road points={points} />;
}

function Chevrons({ points, color }: { points: XZ[]; color: string }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const geometry = useDisposable(
    useMemo(() => {
      const shape = new THREE.Shape();
      shape.moveTo(-1.1, -0.7);
      shape.lineTo(0, 0.7);
      shape.lineTo(1.1, -0.7);
      shape.lineTo(0.7, -0.7);
      shape.lineTo(0, 0.15);
      shape.lineTo(-0.7, -0.7);
      shape.closePath();
      const g = new THREE.ShapeGeometry(shape);
      g.rotateX(-Math.PI / 2);
      g.rotateY(Math.PI);
      return g;
    }, []),
  );
  const material = useMemo(
    () =>
      new THREE.MeshBasicMaterial({
        color: new THREE.Color(color).lerp(new THREE.Color('#ffffff'), 0.65),
      }),
    [color],
  );
  const lengths = useMemo(() => cumulative(points), [points]);
  const total = lengths[lengths.length - 1] ?? 0;
  const count = Math.max(1, Math.floor(total / 16));
  useLayoutEffect(() => {
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const one = new THREE.Vector3(1, 1, 1);
    for (let i = 0; i < count; i += 1) {
      const { p, heading } = pointAt(points, lengths, (i + 0.5) / count);
      q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), heading);
      m.compose(new THREE.Vector3(p.x, 0.26, p.z), q, one);
      ref.current?.setMatrixAt(i, m);
    }
    if (ref.current) {
      ref.current.instanceMatrix.needsUpdate = true;
      ref.current.computeBoundingSphere();
    }
  }, [count, points, lengths]);
  useLayoutEffect(() => () => material.dispose(), [material]);
  return <instancedMesh ref={ref} args={[geometry, material, count]} />;
}

function MovingTruck({ points, animate }: { points: XZ[]; animate: boolean }) {
  const ref = useRef<THREE.Group>(null);
  const lengths = useMemo(() => cumulative(points), [points]);
  const place = (t: number) => {
    const { p, heading } = pointAt(points, lengths, t);
    ref.current?.position.set(p.x, 0.15, p.z);
    ref.current?.rotation.set(0, heading, 0);
  };
  useLayoutEffect(() => place(0.5));
  useFrame(({ clock }) => {
    if (!animate) return;
    const total = lengths[lengths.length - 1] ?? 1;
    // ~14 units/s; a short pause at each end keeps the direction legible.
    const cycle = total / 14 + 2;
    const phase = (clock.getElapsedTime() % cycle) - 1;
    place(Math.min(1, Math.max(0, phase / (cycle - 2))));
  });
  return (
    <group ref={ref} scale={1.25}>
      <Truck at={[0, 0, 0]} shadows={false} />
    </group>
  );
}

function DashSlice({
  points,
  width,
  material,
}: {
  points: XZ[];
  width: number;
  material: THREE.Material;
}) {
  const geometry = useDisposable(useMemo(() => ribbonGeometry(points, width), [points, width]));
  return <mesh geometry={geometry} material={material} renderOrder={2} />;
}

function DashedRibbon({
  points,
  width,
  material,
}: {
  points: XZ[];
  width: number;
  material: THREE.Material;
}) {
  const slices = useMemo(() => {
    const out: XZ[][] = [];
    for (let i = 0; i + 3 < points.length; i += 6) out.push(points.slice(i, i + 4));
    return out;
  }, [points]);
  return (
    <>
      {slices.map((slice, i) => (
        <DashSlice key={i} points={slice} width={width} material={material} />
      ))}
    </>
  );
}

export interface TransferLane {
  transfer: NetworkTransfer;
  visual: TransferVisual;
  /** Polyline donor -> recipient along the road network. */
  points: XZ[];
  lane: number;
}

function laneOffset(lane: number): number {
  return (lane % 2 ? 1 : -1) * (1.3 + Math.floor(lane / 2) * 2.4);
}

function TransferPath({
  lane,
  highlighted,
  animate,
}: {
  lane: TransferLane;
  highlighted: boolean;
  animate: boolean;
}) {
  const { visual } = lane;
  const points = useMemo(
    () => offsetPolyline(lane.points, laneOffset(lane.lane)),
    [lane.points, lane.lane],
  );
  const width = highlighted ? 3 : 2.2;
  const geometry = useDisposable(useMemo(() => ribbonGeometry(points, width), [points, width]));
  const material = useMemo(
    () =>
      new THREE.MeshBasicMaterial({
        color: TRANSFER_COLOR[visual],
        transparent: true,
        opacity: highlighted ? 0.98 : 0.85,
        depthWrite: false,
      }),
    [visual, highlighted],
  );
  useLayoutEffect(() => () => material.dispose(), [material]);
  return (
    <group position={[0, 0.2, 0]}>
      {visual === 'proposed' ? (
        <DashedRibbon points={points} width={width} material={material} />
      ) : (
        <mesh geometry={geometry} material={material} renderOrder={2} />
      )}
      <Chevrons points={points} color={TRANSFER_COLOR[visual]} />
      {visual === 'in_transit' ? <MovingTruck points={points} animate={animate} /> : null}
    </group>
  );
}

export function TransferPaths({
  lanes,
  highlightId,
  animate,
}: {
  lanes: TransferLane[];
  highlightId: string | null;
  animate: boolean;
}) {
  return (
    <group>
      {lanes.map((lane) => (
        <TransferPath
          key={lane.transfer.transfer_id}
          lane={lane}
          animate={animate}
          highlighted={
            highlightId !== null &&
            (lane.transfer.donor_facility_id === highlightId ||
              lane.transfer.recipient_facility_id === highlightId)
          }
        />
      ))}
    </group>
  );
}

/** A directed route marked unavailable: red dashed line along the network with a barrier. */
export function ClosedRoute({ points }: { points: XZ[] }) {
  const { materials } = useAssets();
  const shifted = useMemo(() => offsetPolyline(points, 4.2), [points]);
  const material = useMemo(
    () =>
      new THREE.MeshBasicMaterial({
        color: '#b54747',
        transparent: true,
        opacity: 0.9,
        depthWrite: false,
      }),
    [],
  );
  useLayoutEffect(() => () => material.dispose(), [material]);
  const lengths = useMemo(() => cumulative(shifted), [shifted]);
  const start = useMemo(() => pointAt(shifted, lengths, 0.04), [shifted, lengths]);
  return (
    <group position={[0, 0.18, 0]}>
      <DashedRibbon points={shifted} width={1.1} material={material} />
      <group position={[start.p.x, 0, start.p.z]} rotation={[0, start.heading, 0]}>
        {[-1.6, 0, 1.6].map((dx, i) => (
          <mesh
            key={dx}
            material={i === 1 ? materials.white : materials.barrier}
            position={[dx, 0.55, 0]}
          >
            <boxGeometry args={[1.5, 1.1, 0.45]} />
          </mesh>
        ))}
      </group>
    </group>
  );
}
