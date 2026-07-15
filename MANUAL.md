# Physics Dropper — User Manual

Drop selected objects into rigid body or cloth physics in one click, tweak, then bake to keyframes.

## Where it lives

3D Viewport → press **N** → **PhyDrop** tab.

## Core workflow (start here)

1. **Select** one or more mesh objects.
2. Pick a mode: **Rigidbody** or **Cloth** (top toggle).
3. Press **Drop** (or **V**). Simulation starts playing.
4. Watch it settle. Scrub / **Pause–Play** as needed.
5. Press **Apply** (or **Shift+V**) to freeze result, or **Reset** (X) to bail out.

Drop button is greyed out until a mesh is selected.

## Buttons

| Button | Does |
|--------|------|
| **Rigidbody / Cloth** | Choose simulation type (before dropping) |
| **Drop** | Apply physics to selection and start sim |
| **Apply** | Finalize sim at current frame, keep result |
| **Reset** | Remove all physics, revert scene |
| **Bake to Keyframes** | Convert sim (up to current frame) to keyframes — rigidbody only |
| **Exit Drop Mode** | Leave editing but keep sim running |
| **Pause/Play Simulation** | Toggle playback |

## Hotkeys (customizable in Preferences → Add-ons → Physics Dropper)

| Key | Action |
|-----|--------|
| **V** | Drop |
| **Shift+V** | Apply |
| **F** | Force Mode (while sim running) |

---

## Rigidbody mode

Two sub-panels (collapsed by default), edit *before* dropping:

**Active Settings** — objects that move/fall:
- **Shape** — collision shape (Convex Hull, Mesh, Box, Sphere, Capsule, Cylinder, Cone, Compound)
- **Mass**, **Friction**, **Bounciness**, **Margin**
- **Damping Translation / Rotation**
- **Use Proxy for Highpoly** — auto voxel/decimate proxy for heavy meshes (Voxel Size / Decimate Rate)

**Passive Settings** — static colliders (floors, walls): Shape, Friction, Bounciness, Margin, proxy option.

**World Settings** — global sim: Start/End Frame, Substeps Per Frame, Solver Iterations, Split Impulse.

> Objects pass through each other → raise Solver Iterations / Substeps. Jitter → enable Split Impulse.

---

## Cloth mode

Pick a **Preset** first (Cotton, Denim, Leather, Rubber, Silk), then refine in sub-panels:

- **Stiffness** — Tension, Compression, Shear, Bending
- **Damping** — same four channels
- **Internal Spring** (toggle in header) — soft-body volume
- **Pressure** (toggle) — inflatables (balloons, cushions)
- **Self Collision** (toggle) — Friction, Distance, Impulse Clamping
- **Advanced Cloth Settings** — Quality Steps, Collision Quality/Distance/Clamping, Mass, Air Viscosity
- **World Collision Settings** — Simulation Length, Damping, Outer/Inner Thickness, Friction, Collider Fatten, proxy option

---

## Force fields (during simulation)

- **Add Simple Force** — static force field button.
- **Force Mode (F)** — interactive:
  - Move mouse to position force in 3D
  - Mouse wheel to scale distance
  - Hold **Ctrl** to snap to surface under cursor
- Sliders: **Strength** (−1000…1000), **Flow** (converts to air flow, good for cloth), **Distance**.

## Earthquake (during simulation)

Shakes all active physics objects.
- **Earthquake** slider — intensity 0–100%
- **X / Y / Z** toggles — which axes shake

Non-destructive: driven by F-curve noise modifiers, editable in Graph Editor.

## Baking

Rigidbody only. Play to the frame you want, pause, press **Bake to Keyframes**. Sim becomes plain keyframes (faster playback/render, editable). Only bakes up to current frame; preserves earthquake/force effects.
