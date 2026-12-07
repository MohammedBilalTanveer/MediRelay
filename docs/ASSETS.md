# Assets register

MediRelay Sentinel ships **no external binary assets**: no GLB/GLTF models, no image textures, no
HDR environment maps, no fonts or icon sprites downloaded at runtime, no video. Everything visual is
generated in code at runtime from the repository's own source (D-051).

## Digital Twin (3D) — procedural only

| Element | Source | How it is produced |
| --- | --- | --- |
| Facade, roof, concrete, paving, asphalt, road markings, parking, helipad, solar, grass, field textures | `frontend/src/features/digital-twin/scene/textures.ts` | Drawn onto `<canvas>` with the 2D context and wrapped in `THREE.CanvasTexture`; created once per mounted scene and disposed on unmount. |
| Shared materials | `scene/assets.tsx` | `MeshStandardMaterial` / `MeshPhysicalMaterial` built from the procedural textures; disposed by `SceneAssetsProvider`. |
| Buildings (regional hospital tower + podium + helipad, district hospital, community health centre, primary clinic, central store/warehouse), ambulances, trucks | `scene/buildings.tsx` | Primitive geometries (box, cylinder, extrude) composed per facility type; facade UVs are world-scaled (`scene/scale.ts`) so windows keep a constant size. |
| Terrain, lake, hills, fields, trees, parked cars | `scene/nature.tsx`, `scene/landscapePlan.ts` | Deterministic seeded placement (`seededRandom`, `hashString` in `layout.ts`); trees and cars are instanced meshes. |
| Roads, transfer lanes, chevrons, closed-route barriers | `scene/roads.tsx`, `scene/geometry.ts` | Ribbon geometry generated along the road network and shortest-path routes. |
| Sky and image-based lighting | `@react-three/drei` `<Sky>` and `<Environment>` with `<Lightformer>` children | Analytic sky shader and a procedurally rendered environment map; **no HDR file is fetched** (no `preset` is used). |

The layout is **schematic**: facility positions, terrain and landscape are illustrative and not
geographic, which the UI states next to the scene.

## Third-party code (not assets)

`three`, `@react-three/fiber`, `@react-three/drei`, `recharts` and `lucide-react` are npm
dependencies recorded in `frontend/package.json` and approved in `docs/DECISIONS.md` D-051. Icons
are rendered from `lucide-react` components (ISC licence); no icon files are vendored.

## Rules

- Do not add binary models, textures, HDRs or videos to the repository (repository must stay below
  10 MB). If a future asset is unavoidable, record its source, licence and size here and add a
  `DECISIONS.md` entry first.
- Every GPU resource created in code must be disposed when its component unmounts.
