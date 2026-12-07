/**
 * Landscape dressing: ground, fields, a lake, distant hills, trees and parked cars.
 * Purely illustrative (the layout is schematic); placement is deterministic and kept clear of
 * facility plots and roads so the operational data always reads first.
 */
import { useLayoutEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';

import { seededRandom } from '../layout';
import { useAssets, useDisposable } from './context';
import type { LandscapePlan } from './landscapePlan';

const FOLIAGE_TONES = ['#5f7a4c', '#6b8556', '#557046', '#78905c', '#4f6a44', '#6f7f4e'];

export function Trees({ trees }: { trees: LandscapePlan['trees'] }) {
  const { materials } = useAssets();
  const trunkRef = useRef<THREE.InstancedMesh>(null);
  const broadRef = useRef<THREE.InstancedMesh>(null);
  const coniferRef = useRef<THREE.InstancedMesh>(null);
  const trunkGeo = useDisposable(useMemo(() => new THREE.CylinderGeometry(0.25, 0.38, 3, 6), []));
  const broadGeo = useDisposable(useMemo(() => new THREE.IcosahedronGeometry(2.6, 1), []));
  const coniferGeo = useDisposable(useMemo(() => new THREE.ConeGeometry(2.2, 7, 7), []));
  const broad = useMemo(() => trees.filter((t) => t.kind === 0), [trees]);
  const conifer = useMemo(() => trees.filter((t) => t.kind === 1), [trees]);

  useLayoutEffect(() => {
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const color = new THREE.Color();
    const yAxis = new THREE.Vector3(0, 1, 0);
    trees.forEach((t, i) => {
      q.setFromAxisAngle(yAxis, t.tone * Math.PI * 2);
      m.compose(new THREE.Vector3(t.x, 1.5 * t.s, t.z), q, new THREE.Vector3(t.s, t.s, t.s));
      trunkRef.current?.setMatrixAt(i, m);
    });
    broad.forEach((t, i) => {
      q.setFromAxisAngle(yAxis, t.tone * 7);
      const sy = t.s * (0.85 + t.tone * 0.3);
      m.compose(
        new THREE.Vector3(t.x, (3 + 2.2) * t.s, t.z),
        q,
        new THREE.Vector3(t.s * 1.05, sy, t.s),
      );
      broadRef.current?.setMatrixAt(i, m);
      color.set(FOLIAGE_TONES[Math.floor(t.tone * FOLIAGE_TONES.length)] ?? '#5f7a4c');
      broadRef.current?.setColorAt(i, color);
    });
    conifer.forEach((t, i) => {
      q.setFromAxisAngle(yAxis, t.tone * 5);
      m.compose(
        new THREE.Vector3(t.x, (2.4 + 3.5) * t.s, t.z),
        q,
        new THREE.Vector3(t.s, t.s, t.s),
      );
      coniferRef.current?.setMatrixAt(i, m);
      color.set(t.tone > 0.5 ? '#46603f' : '#4f6845');
      coniferRef.current?.setColorAt(i, color);
    });
    for (const ref of [trunkRef, broadRef, coniferRef]) {
      if (!ref.current) continue;
      ref.current.instanceMatrix.needsUpdate = true;
      if (ref.current.instanceColor) ref.current.instanceColor.needsUpdate = true;
      ref.current.computeBoundingSphere();
    }
  }, [trees, broad, conifer]);

  return (
    <group>
      <instancedMesh
        ref={trunkRef}
        args={[trunkGeo, materials.trunk, trees.length]}
        castShadow
        receiveShadow
      />
      <instancedMesh
        ref={broadRef}
        args={[broadGeo, materials.foliage, broad.length]}
        castShadow
        receiveShadow
      />
      <instancedMesh
        ref={coniferRef}
        args={[coniferGeo, materials.foliage, conifer.length]}
        castShadow
        receiveShadow
      />
    </group>
  );
}

function blobShape(r: number, seed: number): THREE.Shape {
  const rand = seededRandom(seed);
  const shape = new THREE.Shape();
  const n = 40;
  const radii = Array.from({ length: n }, () => r * (0.82 + rand() * 0.3));
  // Smooth the radii so the shoreline is organic rather than jagged.
  const smooth = radii.map(
    (v, i) => (v + (radii[(i + 1) % n] ?? v) + (radii[(i + n - 1) % n] ?? v)) / 3,
  );
  smooth.forEach((rad, i) => {
    const a = (i / n) * Math.PI * 2;
    const x = Math.cos(a) * rad * 1.25;
    const y = Math.sin(a) * rad * 0.85;
    if (i === 0) shape.moveTo(x, y);
    else shape.lineTo(x, y);
  });
  shape.closePath();
  return shape;
}

export function Landscape({ plan, extent }: { plan: LandscapePlan; extent: number }) {
  const { materials } = useAssets();
  const groundSize = extent * 6;
  const lakeGeo = useDisposable(
    useMemo(() => new THREE.ShapeGeometry(blobShape(plan.lake?.r ?? 1, 5), 4), [plan.lake?.r]),
  );
  const shoreGeo = useDisposable(
    useMemo(
      () => new THREE.ShapeGeometry(blobShape((plan.lake?.r ?? 1) + 4.5, 5), 4),
      [plan.lake?.r],
    ),
  );
  return (
    <group>
      <mesh rotation={[-Math.PI / 2, 0, 0]} material={materials.grass} receiveShadow>
        <planeGeometry args={[groundSize, groundSize]} />
      </mesh>
      {plan.fields.map((f, i) => (
        <mesh
          key={i}
          rotation={[-Math.PI / 2, 0, f.rot]}
          position={[f.x, 0.04, f.z]}
          material={materials.fields[f.tex]}
          receiveShadow
        >
          <planeGeometry args={[f.w, f.d]} />
        </mesh>
      ))}
      {plan.lake ? (
        <group position={[plan.lake.x, 0, plan.lake.z]} rotation={[-Math.PI / 2, 0, 0.4]}>
          <mesh
            geometry={shoreGeo}
            material={materials.sand}
            position={[0, 0, 0.06]}
            receiveShadow
          />
          <mesh
            geometry={lakeGeo}
            material={materials.water}
            position={[0, 0, 0.12]}
            receiveShadow
          />
        </group>
      ) : null}
      {plan.hills.map((h, i) => (
        <mesh
          key={i}
          position={[h.x, -2, h.z]}
          scale={[h.r, h.h, h.r * 0.8]}
          material={materials.grass}
          receiveShadow
        >
          <sphereGeometry args={[1, 32, 12, 0, Math.PI * 2, 0, Math.PI / 2]} />
        </mesh>
      ))}
    </group>
  );
}

const CAR_COLOURS = ['#e6e7e4', '#b9bec2', '#4b5157', '#2f3e52', '#6d3b3b', '#8c9298', '#d9d6cc'];

/** Parked cars on a lot, instanced (two draw calls per lot). */
export function ParkedCars({
  origin,
  rotation,
  columns,
  rows,
  seed,
  occupancy = 0.7,
}: {
  origin: [number, number, number];
  rotation: number;
  columns: number;
  rows: number;
  seed: number;
  occupancy?: number;
}) {
  const { materials } = useAssets();
  const bodyRef = useRef<THREE.InstancedMesh>(null);
  const cabinRef = useRef<THREE.InstancedMesh>(null);
  const bodyGeo = useDisposable(useMemo(() => new THREE.BoxGeometry(1.8, 0.75, 4.2), []));
  const cabinGeo = useDisposable(useMemo(() => new THREE.BoxGeometry(1.6, 0.6, 2.2), []));
  const slots = useMemo(() => {
    const rand = seededRandom(seed);
    const out: { x: number; z: number; color: string; flip: boolean }[] = [];
    for (let r = 0; r < rows; r += 1) {
      for (let c = 0; c < columns; c += 1) {
        if (rand() > occupancy) continue;
        out.push({
          x: c * 2.6 - ((columns - 1) * 2.6) / 2,
          z: r === 0 ? -2.6 : 2.6,
          color: CAR_COLOURS[Math.floor(rand() * CAR_COLOURS.length)] ?? '#b9bec2',
          flip: r === 1,
        });
      }
    }
    return out;
  }, [columns, rows, seed, occupancy]);

  useLayoutEffect(() => {
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const color = new THREE.Color();
    const one = new THREE.Vector3(1, 1, 1);
    slots.forEach((s, i) => {
      q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), s.flip ? Math.PI : 0);
      m.compose(new THREE.Vector3(s.x, 0.6, s.z), q, one);
      bodyRef.current?.setMatrixAt(i, m);
      m.compose(new THREE.Vector3(s.x, 1.25, s.z + (s.flip ? 0.3 : -0.3)), q, one);
      cabinRef.current?.setMatrixAt(i, m);
      color.set(s.color);
      bodyRef.current?.setColorAt(i, color);
      cabinRef.current?.setColorAt(i, color.multiplyScalar(0.55));
    });
    for (const ref of [bodyRef, cabinRef]) {
      if (!ref.current) continue;
      ref.current.instanceMatrix.needsUpdate = true;
      if (ref.current.instanceColor) ref.current.instanceColor.needsUpdate = true;
      ref.current.computeBoundingSphere();
    }
  }, [slots]);

  const lotGeo = useDisposable(
    useMemo(() => {
      const g = new THREE.PlaneGeometry(columns * 2.6, 11);
      const uv = g.getAttribute('uv') as THREE.BufferAttribute;
      for (let i = 0; i < uv.count; i += 1) uv.setX(i, (uv.getX(i) * columns) / 4);
      uv.needsUpdate = true;
      return g;
    }, [columns]),
  );
  return (
    <group position={origin} rotation={[0, rotation, 0]}>
      <mesh
        geometry={lotGeo}
        rotation={[-Math.PI / 2, 0, 0]}
        position={[0, 0.07, 0]}
        material={materials.parking}
        receiveShadow
      />
      {slots.length ? (
        <>
          <instancedMesh
            ref={bodyRef}
            args={[bodyGeo, materials.vehicle, slots.length]}
            castShadow
          />
          <instancedMesh
            ref={cabinRef}
            args={[cabinGeo, materials.vehicle, slots.length]}
            castShadow
          />
        </>
      ) : null}
    </group>
  );
}
