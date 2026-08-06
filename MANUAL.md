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

Top of the panel picks where colliders come from — see [Choosing your colliders](#choosing-your-colliders).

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

Top of the World Collision Settings panel picks where colliders come from — see below.

---

## Choosing your colliders

By default Drop merges every *unselected* mesh in the scene into a temporary
collider object. To leave something out you have to hide it — and toggling a
collection off/on again unhides everything inside it.

The **Colliders** row at the top of **Passive Settings** (rigidbody) or **World
Collision Settings** (cloth):

| Mode | Collision geometry |
|------|--------------------|
| **Auto** | Every unselected, visible mesh — original behaviour |
| **List** | Only what you put in the collider list |
| **None** | Nothing generated; your own passive rigid bodies / collision objects |

Current mode is shown above the Drop button.

### Collider list (List mode)

| Button | Does |
|--------|------|
| **+** | Add selected objects |
| **Collection** | Add active collection — contents resolved at Drop, so later additions count |
| **−** | Remove highlighted entry |
| **Cursor** | Select what the list resolves to, to check coverage |
| **Trash** | Clear the list |

Hidden objects work as list members. They become collision geometry without being
unhidden or selected — including objects hidden with H, hidden via the monitor
icon, and objects inside excluded collections. Nothing about your visibility setup
is changed.

Empty list → no collider and a warning. It never silently falls back to Auto.

### None mode

- Rigidbody: passive rigid bodies must sit in the **RigidBodyWorld** collection
  (adding them via the Physics tab does this for you)
- Cloth: colliders need a **Collision** modifier
- Nothing collidable in the scene → Drop still runs, reports a warning
- Earthquake shakes the generated collider, so it is unavailable in this mode
- Collider-specific settings grey out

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
