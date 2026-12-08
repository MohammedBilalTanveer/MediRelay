/**
 * Healthcare network Digital Twin — 3D scene (lazy-loaded; see DigitalTwinPage).
 *
 * Every operational fact shown here (facility status, health, routes, transfers) comes from
 * `GET /api/v1/network/overview`; the landscape is illustrative dressing. Lighting is a physically
 * based daylight rig (sun + sky + procedural environment reflections) with baked soft shadows.
 */
import {
  AdaptiveDpr,
  Environment,
  Lightformer,
  OrbitControls,
  PerformanceMonitor,
  Sky,
} from '@react-three/drei';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { useEffect, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';

import {
  facilityHealth,
  layoutCampuses,
  roadNetwork,
  type RoadLink,
  shortestPath,
  SITE_RADIUS,
  transferVisual,
  type SitePosition,
} from '../layout';
import type { NetworkOverview } from '../types';
import { SceneAssetsProvider } from './assets';
import { LabelLayerContext } from './context';
import { pathPolyline, sampleCurve, type SiteCircle, type XZ } from './geometry';
import { planLandscape } from './landscapePlan';
import { Landscape, Trees } from './nature';
import { ClosedRoute, Roads, TransferPaths, type TransferLane } from './roads';
import { FacilitySite } from './site';

export type ViewCommand = 'reset' | 'zoomIn' | 'zoomOut' | 'rotateLeft' | 'rotateRight';

export interface TwinSceneProps {
  data: NetworkOverview;
  selectedId: string | null;
  onSelect: (id: string | null) => void;
  reducedMotion: boolean;
  /** Incrementing `n` re-issues the same command. */
  command: { kind: ViewCommand; n: number } | null;
}

/** The subset of drei's OrbitControls the camera rig uses. */
interface OrbitLike {
  target: THREE.Vector3;
  update: () => void;
}

const SUN = new THREE.Vector3(-280, 260, 110);
const DEFAULT_POLAR = 0.92;
const DEFAULT_AZIMUTH = 0.55;
const MAX_DISTANCE = 1700;

/**
 * Camera distance that frames a ground disc of `radius` at the default tilt: the disc's depth is
 * foreshortened by the tilt, its width must fit the horizontal field of view (aspect-aware).
 */
function fitDistance(radius: number, fovDeg: number, aspect: number): number {
  const vHalf = THREE.MathUtils.degToRad(fovDeg) / 2;
  const hHalf = Math.atan(Math.tan(vHalf) * aspect);
  const depth = radius * Math.cos(DEFAULT_POLAR) + 40; // + headroom for roofs and labels
  return Math.max(depth / Math.tan(vHalf), radius / Math.tan(hHalf)) * 1.02;
}

function CameraRig({
  focus,
  radius,
  command,
  reducedMotion,
}: {
  focus: SitePosition | null;
  /** Radius of the ground disc holding every campus (world units). */
  radius: number;
  command: TwinSceneProps['command'];
  reducedMotion: boolean;
}) {
  const controls = useThree((s) => s.controls) as unknown as OrbitLike | null;
  const camera = useThree((s) => s.camera);
  const invalidate = useThree((s) => s.invalidate);
  const aspect = useThree((s) => s.size.width / Math.max(1, s.size.height));
  const goal = useRef<{ target: THREE.Vector3; distance: number } | null>(null);
  const fov = camera instanceof THREE.PerspectiveCamera ? camera.fov : 32;
  const homeDistance = Math.min(MAX_DISTANCE, fitDistance(radius, fov, aspect));

  const setGoal = (target: THREE.Vector3, distance: number) => {
    goal.current = { target, distance };
    invalidate();
  };

  useEffect(() => {
    if (!controls) return;
    if (focus)
      setGoal(
        new THREE.Vector3(focus.x, 0, focus.z),
        THREE.MathUtils.clamp(homeDistance * 0.4, 170, 340),
      );
    else setGoal(new THREE.Vector3(0, 0, 0), homeDistance);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- re-run when focus or framing changes
  }, [focus?.id, controls, Math.round(homeDistance)]);

  useEffect(() => {
    if (!command || !controls) return;
    const offset = camera.position.clone().sub(controls.target);
    const spherical = new THREE.Spherical().setFromVector3(offset);
    if (command.kind === 'reset') {
      spherical.set(homeDistance, DEFAULT_POLAR, DEFAULT_AZIMUTH);
      camera.position.copy(new THREE.Vector3().setFromSpherical(spherical));
      setGoal(new THREE.Vector3(0, 0, 0), homeDistance);
      return;
    }
    if (command.kind === 'zoomIn' || command.kind === 'zoomOut') {
      const factor = command.kind === 'zoomIn' ? 0.8 : 1.25;
      setGoal(
        controls.target.clone(),
        THREE.MathUtils.clamp(spherical.radius * factor, 90, MAX_DISTANCE),
      );
      return;
    }
    spherical.theta += command.kind === 'rotateLeft' ? -Math.PI / 8 : Math.PI / 8;
    camera.position.copy(
      controls.target.clone().add(new THREE.Vector3().setFromSpherical(spherical)),
    );
    controls.update();
    invalidate();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- run once per issued command
  }, [command?.n]);

  useFrame((_, delta) => {
    const g = goal.current;
    if (!g || !controls) return;
    const offset = camera.position.clone().sub(controls.target);
    const k = reducedMotion ? 1 : 1 - Math.exp(-delta * 4);
    controls.target.lerp(g.target, k);
    const radius = THREE.MathUtils.lerp(offset.length(), g.distance, k);
    camera.position.copy(controls.target).add(offset.setLength(radius));
    controls.update();
    const done =
      controls.target.distanceTo(g.target) < 0.05 && Math.abs(radius - g.distance) < 0.05;
    if (done) goal.current = null;
    else invalidate();
  });
  return null;
}

/**
 * Static shadow map: the scene's casters never move (moving trucks cast no shadow), so the map is
 * rendered for the first few frames after mount or a data change, then frozen for performance.
 */
function StaticShadows({ version }: { version: unknown }) {
  const get = useThree((s) => s.get);
  const frames = useRef(0);
  useEffect(() => {
    const { gl, invalidate } = get();
    gl.shadowMap.autoUpdate = false;
    frames.current = 0;
    invalidate();
    return () => {
      get().gl.shadowMap.autoUpdate = true;
    };
  }, [get, version]);
  useFrame((state) => {
    if (frames.current < 6) {
      state.gl.shadowMap.needsUpdate = true;
      frames.current += 1;
      state.invalidate();
    }
  });
  return null;
}

/** Polyline along the road network between two facilities (null if unreachable). */
function routeLine(
  links: RoadLink[],
  circles: Map<string, SiteCircle>,
  from: string,
  to: string,
): XZ[] | null {
  const ids = shortestPath(links, from, to);
  const path = ids?.map((id) => circles.get(id)).filter((c): c is SiteCircle => !!c);
  return path && path.length > 1 ? pathPolyline(path) : null;
}

function SceneContent({ data, selectedId, onSelect, reducedMotion, command }: TwinSceneProps) {
  const sites = useMemo(() => layoutCampuses(data.nodes), [data.nodes]);
  const siteById = useMemo(() => new Map(sites.map((s) => [s.id, s])), [sites]);
  const circles = useMemo(() => {
    const out = new Map<string, SiteCircle>();
    for (const n of data.nodes) {
      const p = siteById.get(n.facility.id);
      if (p) out.set(p.id, { id: p.id, x: p.x, z: p.z, r: SITE_RADIUS[n.facility.facility_type] });
    }
    return out;
  }, [data.nodes, siteById]);
  const links = useMemo(() => roadNetwork(sites), [sites]);
  const extent = useMemo(
    () => Math.max(160, ...sites.map((s) => Math.max(Math.abs(s.x), Math.abs(s.z)) + 60)),
    [sites],
  );
  const frameRadius = useMemo(
    () => Math.max(120, ...[...circles.values()].map((c) => Math.hypot(c.x, c.z) + c.r * 1.25)),
    [circles],
  );
  const landscape = useMemo(() => {
    const obstacles = [...circles.values()].map((c) => ({ x: c.x, z: c.z, r: c.r * 1.35 }));
    const polylines = links.flatMap((l) => {
      const a = siteById.get(l.aId);
      const b = siteById.get(l.bId);
      return a && b ? [{ points: sampleCurve(a, b, 24), halfWidth: 5.5 }] : [];
    });
    return planLandscape(obstacles, polylines, extent);
  }, [circles, links, siteById, extent]);

  const lanes = useMemo<TransferLane[]>(() => {
    const perRoute = new Map<string, number>();
    return data.transfers.flatMap((t) => {
      const visual = transferVisual(t.status);
      const points = routeLine(links, circles, t.donor_facility_id, t.recipient_facility_id);
      if (!visual || !points) return [];
      const key = [t.donor_facility_id, t.recipient_facility_id].sort().join('|');
      const lane = perRoute.get(key) ?? 0;
      perRoute.set(key, lane + 1);
      return [{ transfer: t, visual, points, lane }];
    });
  }, [data.transfers, links, circles]);

  const closedRoutes = useMemo(
    () =>
      data.edges
        .filter((e) => e.status !== 'available')
        .flatMap((e) => {
          const points = routeLine(links, circles, e.from_facility_id, e.to_facility_id);
          return points ? [{ id: e.route_id, points }] : [];
        }),
    [data.edges, links, circles],
  );

  const focus = selectedId ? (siteById.get(selectedId) ?? null) : null;

  return (
    <>
      <Sky
        distance={4500}
        sunPosition={[SUN.x, SUN.y, SUN.z]}
        turbidity={5.5}
        rayleigh={1.1}
        mieCoefficient={0.004}
        mieDirectionalG={0.82}
      />
      <fog attach="fog" args={['#d6dfe4', extent * 2.2, extent * 5.2]} />
      <hemisphereLight args={['#e3ecf2', '#5f6f52', 0.42]} />
      <directionalLight
        position={SUN}
        intensity={3.1}
        color="#fff4e6"
        castShadow
        shadow-mapSize={[4096, 4096]}
        shadow-bias={-0.00025}
        shadow-normalBias={0.5}
        shadow-camera-left={-extent * 1.25}
        shadow-camera-right={extent * 1.25}
        shadow-camera-top={extent * 1.25}
        shadow-camera-bottom={-extent * 1.25}
        shadow-camera-near={50}
        shadow-camera-far={2400}
      />
      {/* Procedural environment for glass/water reflections — nothing is downloaded. */}
      <Environment resolution={256} frames={1} environmentIntensity={0.38}>
        <Lightformer
          form="rect"
          intensity={1.6}
          color="#eef4f8"
          position={[0, 60, 0]}
          rotation-x={Math.PI / 2}
          scale={[300, 300, 1]}
        />
        <Lightformer
          form="rect"
          intensity={0.9}
          color="#cfdde6"
          position={[0, 20, -120]}
          scale={[260, 40, 1]}
        />
        <Lightformer
          form="rect"
          intensity={0.6}
          color="#d9d2c4"
          position={[120, 15, 60]}
          rotation-y={-Math.PI / 2}
          scale={[200, 30, 1]}
        />
        <Lightformer
          form="rect"
          intensity={0.5}
          color="#8c9a7c"
          position={[0, -30, 0]}
          rotation-x={-Math.PI / 2}
          scale={[300, 300, 1]}
        />
      </Environment>

      <Landscape plan={landscape} extent={extent} />
      <Roads links={links} sites={circles} />
      {closedRoutes.map((r) => (
        <ClosedRoute key={r.id} points={r.points} />
      ))}
      <Trees trees={landscape.trees} />
      {data.nodes.map((node) => {
        const position = siteById.get(node.facility.id);
        if (!position) return null;
        return (
          <FacilitySite
            key={node.facility.id}
            node={node}
            position={position}
            health={facilityHealth(node)}
            selected={node.facility.id === selectedId}
            animate={!reducedMotion}
            onSelect={onSelect}
          />
        );
      })}
      <TransferPaths lanes={lanes} highlightId={selectedId} animate={!reducedMotion} />

      <OrbitControls
        makeDefault
        enableDamping={!reducedMotion}
        dampingFactor={0.08}
        minDistance={90}
        maxDistance={MAX_DISTANCE}
        minPolarAngle={0.3}
        maxPolarAngle={1.2}
        target={[0, 0, 0]}
      />
      <CameraRig
        focus={focus}
        radius={frameRadius}
        command={command}
        reducedMotion={reducedMotion}
      />
      <StaticShadows version={data} />
    </>
  );
}

export default function TwinScene(props: TwinSceneProps) {
  const [dpr, setDpr] = useState<number>(Math.min(2, window.devicePixelRatio || 1));
  const labelLayer = useRef<HTMLDivElement>(null);
  const extentGuess = 400;
  const home = new THREE.Vector3().setFromSpherical(
    new THREE.Spherical(extentGuess * 2.6, DEFAULT_POLAR, DEFAULT_AZIMUTH),
  );
  return (
    <LabelLayerContext.Provider value={labelLayer}>
      <div className="relative h-full w-full">
        <Canvas
          shadows
          dpr={dpr}
          frameloop={props.reducedMotion ? 'demand' : 'always'}
          camera={{ fov: 32, near: 1, far: 6000, position: [home.x, home.y, home.z] }}
          gl={{
            antialias: true,
            powerPreference: 'high-performance',
            preserveDrawingBuffer: false,
          }}
          onCreated={({ gl }) => {
            gl.toneMapping = THREE.ACESFilmicToneMapping;
            gl.toneMappingExposure = 1.0;
          }}
          onPointerMissed={() => props.onSelect(null)}
        >
          <PerformanceMonitor
            onDecline={() => setDpr(1)}
            onIncline={() => setDpr(Math.min(2, window.devicePixelRatio || 1))}
          >
            <AdaptiveDpr pixelated={false} />
            <SceneAssetsProvider>
              <SceneContent {...props} />
            </SceneAssetsProvider>
          </PerformanceMonitor>
        </Canvas>
        <div ref={labelLayer} className="pointer-events-none absolute inset-0 overflow-hidden" />
      </div>
    </LabelLayerContext.Provider>
  );
}
