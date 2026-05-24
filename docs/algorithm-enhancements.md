# Halftone Algorithm Enhancements

This document describes proposed improvements to the current halftone facade workflow. It focuses on four areas:

- better halftone algorithms
- automatic and manual algorithm selection
- fabrication safety checks
- user-facing mode names, hints, and tradeoffs

The current project already has a clean deterministic pipeline:

1. Fit the source image to the facade.
2. Split the facade into panels.
3. Sample image brightness on a regular or staggered grid.
4. Convert brightness to hole size.
5. Assign holes to panels.
6. Render/export preview, SVG, DXF, and 3D scene data.

That approach is simple, fast, and predictable. The main limitation is that it treats every halftone cell independently. It does not optimize global photographic smoothness, does not preserve tone exactly when hole sizes are fixed, and does not fully validate manufacturing constraints such as minimum web distance, kerf, or mounting collisions.

## Proposed Mode Structure

The algorithms should be exposed as production-oriented modes, not raw academic names.

| User-facing mode | Internal algorithm | Best for | Main tradeoff |
| --- | --- | --- | --- |
| Balanced | Current grid average with variable hole size | Fast previews and general facade output | Can show grid texture in smooth gradients |
| Smooth Photo | Blue-noise or void-and-cluster sampling | Photographic images, faces, gradients, organic imagery | Slower and less mechanically regular |
| Exact Tone | Ordered dithering or error diffusion with fixed hole sizes | Fixed punch tooling, fixed hole diameters, strict tone reproduction | More dots/hole count and possible local texture |
| Production Safe | Current or selected halftone plus full fabrication validation | Manufacturing-ready output | May remove, shrink, or flag holes |
| Manual Expert | User-selected algorithm and constraints | Advanced users and testing | Requires understanding settings |

The UI should also support:

- Automatic mode selection.
- Manual override.
- "Lock algorithm" option to disable automatic switching.
- Info hints explaining visual quality, fabrication impact, and performance.

## Automatic vs Manual Switching

The algorithms can be implemented together under one pipeline if the halftone generation stage becomes strategy-based.

Recommended design:

```text
Input image + facade config
        |
        v
Algorithm selector
        |
        +--> Grid variable-size
        +--> Blue-noise smooth photo
        +--> Fixed-hole tone accuracy
        +--> Hybrid / production-safe variant
        |
        v
Constraint validator
        |
        v
Panel assignment + preview/export
```

Automatic switching is valid if it is transparent and reversible. The app can choose a default algorithm based on manufacturing and image settings, while allowing the user to lock a specific mode.

### Recommended Automatic Selection Rules

```mermaid
flowchart TD
    A["Start Halftone Generation"] --> B{"Fixed hole diameter or punch-only tooling?"}
    B -->|Yes| C["Exact Tone Mode"]
    B -->|No| D{"Image contains smooth photo/gradient content?"}
    D -->|Yes| E["Smooth Photo Mode"]
    D -->|No| F{"Fast preview enabled?"}
    F -->|Yes| G["Balanced Mode"]
    F -->|No| H{"Production export requested?"}
    H -->|Yes| I["Production Safe Mode"]
    H -->|No| G

    C --> J["Run Constraint Validation"]
    E --> J
    G --> J
    I --> J
```

### Manual Override

Manual switching should be available because automatic selection will never understand every design intent. Some users may prefer a visible mechanical grid. Others may want a photographic look even if it takes longer.

Recommended controls:

| Control | Type | Purpose |
| --- | --- | --- |
| Halftone mode | segmented control or dropdown | Balanced, Smooth Photo, Exact Tone, Production Safe, Manual Expert |
| Auto select | toggle | Allows the app to pick the best mode |
| Lock current mode | toggle | Prevents automatic switching after user chooses a mode |
| Fabrication safety | toggle | Enables/disables validation pass |
| Safety response | dropdown | Warn only, auto-shrink, auto-remove, fail export |

## Visual Pipeline

```mermaid
flowchart LR
    A["Source Image"] --> B["Grayscale + Facade Crop"]
    B --> C["Tone Map"]
    C --> D{"Halftone Strategy"}
    D --> E["Variable-size Grid"]
    D --> F["Blue-noise Smooth Photo"]
    D --> G["Fixed-hole Tone Accuracy"]
    E --> H["Candidate Holes"]
    F --> H
    G --> H
    H --> I["Constraint Checks"]
    I --> J["Panel Assignment"]
    J --> K["2D Preview"]
    J --> L["SVG/DXF Export"]
    J --> M["3D Viewer"]
```

## Algorithm 1: Balanced Mode

Balanced Mode is the current algorithm with refinements.

### How It Works

The image is divided into a square or staggered grid. For every cell:

1. Compute average grayscale value.
2. Convert grayscale to normalized tone.
3. Apply tone curve: linear, gamma, or S-curve.
4. Convert tone to hole size.
5. Optionally quantize size to a fixed step.
6. Add the shape if it fits inside the panel net area.

```text
Dark area   -> larger holes
Light area  -> smaller holes or no holes
```

### Strengths

- Fast.
- Predictable.
- Easy to preview interactively.
- Simple to export to SVG/DXF.
- Good for architectural patterns where visible regularity is acceptable.

### Weaknesses

- Smooth gradients can show grid artifacts.
- Local tone is based only on each cell average.
- Does not distribute error across neighboring cells.
- Can miss photographic detail at small scales.

### Suggested Enhancements

- Use integral images for faster cell averaging.
- Add adaptive cell subdivision in high-detail areas.
- Add per-cell jitter with minimum spacing checks.
- Add local contrast compensation.
- Add a post-validation pass for hole spacing and edge clearance.

## Algorithm 2: Smooth Photo Mode

Smooth Photo Mode is intended for photographic output. The goal is to reduce visible grid patterns and create a more natural dot distribution.

Recommended algorithm:

- blue-noise sampling
- void-and-cluster mask
- or Poisson-disc-like candidate placement with tone-driven density

### What Blue Noise Means

Blue-noise patterns distribute points irregularly but evenly. They avoid obvious rows, columns, and clumps. Human vision tends to perceive blue-noise dot fields as smoother than regular grids, especially in gradients and photographs.

```text
Regular grid:

o   o   o   o   o
o   o   o   o   o
o   o   o   o   o

Blue-noise-like:

o     o  o
   o       o
 o    o
      o   o
```

### How It Would Work

1. Convert the image to a tone map.
2. Generate candidate points using a blue-noise distribution.
3. Use local brightness to decide dot density and/or dot size.
4. Enforce minimum distance between holes.
5. Assign accepted holes to panels.
6. Run fabrication safety checks.

```mermaid
flowchart TD
    A["Tone Map"] --> B["Generate Blue-noise Candidates"]
    B --> C["Evaluate Local Brightness"]
    C --> D{"Tone Requires Hole?"}
    D -->|No| E["Reject Candidate"]
    D -->|Yes| F["Assign Size or Density"]
    F --> G{"Spacing Safe?"}
    G -->|No| E
    G -->|Yes| H["Accept Hole"]
```

### Strengths

- Best visual smoothness for photos.
- Less mechanical grid texture.
- Better gradients.
- Can represent organic image detail more naturally.

### Weaknesses

- Slower than the current grid method.
- Harder to predict manually.
- May be less suitable for projects that need strict row/column alignment.
- More complex to validate for fabrication.

### Recommended User Hint

> Smooth Photo reduces visible grid patterns and gives gradients and photos a softer look. It may take longer and can produce less regular hole placement.

## Algorithm 3: Exact Tone Mode

Exact Tone Mode is for cases where hole size is fixed or limited to a small set of tooling sizes.

### What "Tone Accuracy On Fixed Holes" Means

In the current variable-size approach, tone is represented mostly by changing hole diameter:

```text
dark pixel  -> large hole
light pixel -> small hole
```

But some manufacturing processes cannot freely vary hole size. For example, a punch machine may only support:

```text
8 mm holes only
```

or:

```text
8 mm, 12 mm, and 16 mm tools only
```

If every hole has the same diameter, then the app cannot make dark areas darker by increasing hole size. Instead, it must change how many holes are present in each area.

That is tone accuracy on fixed holes:

```text
dark area  -> more fixed-size holes
light area -> fewer fixed-size holes
```

The goal is for the average open area in a region to match the source image tone.

### Visual Example

```text
Light tone:

o       o

Mid tone:

o   o   o
  o   o

Dark tone:

o o o o o
 o o o o
o o o o o
```

### Recommended Algorithms

Use one of:

- ordered dithering
- error diffusion
- threshold matrix / blue-noise mask

### Ordered Dithering

Ordered dithering compares local brightness against a repeating threshold matrix. It is fast and predictable.

Strengths:

- Very fast.
- Stable and repeatable.
- Good for preview.
- Easy to implement.

Weaknesses:

- Can show repeating texture.
- Less natural than blue-noise masks.

### Error Diffusion

Error diffusion places or skips holes while pushing the tone error into neighboring cells. Floyd-Steinberg is the classic example.

Strengths:

- Better tone accuracy than simple thresholding.
- Good for images with gradual tone changes.

Weaknesses:

- Directional artifacts can appear.
- Harder to parallelize.
- Needs fabrication checks after placement.

### Tone Area Calculation

For fixed holes, the algorithm should compare target open area against actual open area:

```text
target_open_area = region_area * desired_openness
actual_open_area = number_of_holes * area_per_hole
error = target_open_area - actual_open_area
```

For circular holes:

```text
area_per_hole = pi * radius^2
```

For square holes:

```text
area_per_hole = side^2
```

The algorithm should choose hole count so actual open area approximates target open area.

### Recommended User Hint

> Exact Tone keeps hole sizes fixed or limited to tool sizes, then changes the number of holes to match brightness. Use this for punch tooling or strict fabrication catalogs.

## Algorithm 4: Production Safe Mode

Production Safe Mode should not be a separate visual algorithm only. It should be a validation and repair layer that can run after any halftone mode.

The app can expose it as a mode for simplicity, but internally it should be a constraint pass.

```text
Balanced + safety checks
Smooth Photo + safety checks
Exact Tone + safety checks
```

This means automatic switching and manual modes can still share one fabrication safety engine.

## Fabrication Safety

Fabrication safety means the generated design can actually be cut, punched, folded, mounted, and handled without weak bridges, collisions, or invalid geometry.

The current app already checks some simple edge conditions, such as whether a hole center is inside the panel net rectangle and whether mounting features fit in flange bands. Production safety should go further.

## Required Constraint Checks

### 1. Minimum Web Distance Between Holes

The web is the remaining material between two holes. If holes are too close, the material can tear, warp, or fail.

```text
Invalid:

  O O
   ^
   too little metal between holes

Valid:

  O     O
    ^
    enough web distance
```

For circles:

```text
center_distance >= r1 + r2 + min_web
```

For other shapes, use conservative bounding circles first, then shape-specific checks later.

### 2. Minimum Edge Clearance

Every hole must stay away from:

- panel net edge
- gross edge
- flange bend line
- relief cuts
- mounting holes

```text
edge_clearance >= required_minimum
```

This avoids edge cracking, weak corners, and distorted cut geometry.

### 3. Mounting Feature Keepout

Halftone holes should not collide with:

- screw holes
- slots
- tabs
- panel numbering marks
- fastener washers or hidden hardware zones

Use a keepout region around each mounting feature:

```text
keepout_radius = hardware_radius + min_clearance
```

### 4. Bend / Flange Keepout

Holes near bend lines can deform during folding. Add a bend keepout band around flange transitions.

```text
bend_keepout = material_thickness * bend_factor
```

The bend factor should be configurable by material and process.

### 5. Kerf Compensation

Laser, plasma, router, and waterjet cutting remove material width called kerf.

If kerf is ignored:

- holes become larger than intended
- thin bridges become weaker
- edge clearances shrink

Constraint checks should use effective sizes:

```text
effective_hole_size = nominal_hole_size + kerf
effective_clearance = measured_clearance - kerf / 2
```

### 6. Minimum and Maximum Hole Size

Manufacturing process limits should be enforced:

| Process | Typical issue |
| --- | --- |
| Laser | very small holes may overburn or distort |
| Punch | hole sizes limited by available tools |
| CNC/router | inside corners and small radii limited by tool diameter |
| Waterjet | kerf and taper affect tiny details |

The app should already enforce min/max hole size, but the limits should become material/process-aware.

### 7. Minimum Open Area / Structural Ratio

Panels can become too weak if too much material is removed.

Track:

```text
open_area_ratio = total_hole_area / panel_net_area
```

Then enforce:

```text
open_area_ratio <= max_allowed_open_area
```

This can be checked per panel and per local region.

### 8. Local Density Limit

Even if the whole panel is safe, one small area may be over-perforated.

Use sliding windows:

```text
for each local window:
    local_open_area_ratio <= max_local_open_area
```

This prevents weak clusters.

### 9. Shape Validity

Different shapes need different checks:

- circle: radius clearance
- square: corner clearance and rotation
- diamond: diagonal extents
- triangle: sharp corner manufacturability
- slot: end radius and length/width ratio

For export, every shape should produce closed, non-self-intersecting geometry.

### 10. Panel Boundary and Relief Intersection

The current panel outer shape includes relief cuts. Safety checks should test against the actual relief profile, not only rectangular gross/net bounds.

This matters near corners and flange cutouts.

## Constraint Validation Flow

```mermaid
flowchart TD
    A["Candidate Holes"] --> B["Normalize Sizes With Kerf"]
    B --> C["Panel Boundary Check"]
    C --> D["Edge + Bend Keepout"]
    D --> E["Mounting Keepout"]
    E --> F["Hole-to-Hole Spacing"]
    F --> G["Local Density Check"]
    G --> H["Open Area Check"]
    H --> I{"Violations?"}
    I -->|No| J["Accept Geometry"]
    I -->|Yes| K{"Safety Response"}
    K --> L["Warn Only"]
    K --> M["Auto Shrink"]
    K --> N["Auto Remove"]
    K --> O["Fail Export"]
```

## Safety Response Strategies

| Strategy | Behavior | Best for |
| --- | --- | --- |
| Warn only | Keep geometry but list violations | Early design exploration |
| Auto-shrink | Reduce hole sizes until safe | Variable-size halftone |
| Auto-remove | Delete unsafe holes | Fixed-hole/punch workflows |
| Fail export | Block manufacturing files until fixed | Final production output |

Auto-shrink works well for variable-size holes. Auto-remove works better for fixed-hole modes where changing size would violate tooling.

## Better Nesting / Sheet Layout

The project currently places panels in their facade row/column order. This is not real sheet nesting.

Recommended future modes:

| User-facing mode | Internal algorithm | Best for |
| --- | --- | --- |
| Simple Sheet Grid | Current row/column placement | Preview and layout clarity |
| Save Material | MaxRects or Guillotine bin packing | Rectangular panels on stock sheets |
| Advanced Nesting | No-Fit Polygon nesting | Notched panels and irregular profiles |

### MaxRects / Guillotine Packing

These algorithms pack rectangular parts into rectangular stock sheets. They support rotation and spacing.

Use this when panel outlines can be approximated by rectangles.

```mermaid
flowchart LR
    A["Panel Rectangles"] --> B["Sort by Size"]
    B --> C["Place in Free Rectangle"]
    C --> D["Split Remaining Space"]
    D --> E["Repeat Until Packed"]
```

### No-Fit Polygon Nesting

No-Fit Polygon nesting is better when real outlines matter, such as flange relief cuts and notches.

Use this when cutting cost depends on the true outer profile.

Tradeoffs:

- better material savings
- handles irregular shapes
- slower
- more complex implementation
- requires robust polygon operations

## Suggested UI Hints

### Balanced

> Fast and predictable. Good for architectural patterns and quick previews. May show a visible grid in smooth photographic areas.

### Smooth Photo

> Best for photos and gradients. Reduces grid artifacts using an irregular dot distribution. Slower and less mechanically aligned.

### Exact Tone

> Best when hole sizes are fixed by punch tools or a fabrication catalog. Matches brightness by changing hole count instead of hole size.

### Production Safe

> Checks clearances, hole spacing, mounting conflicts, kerf, and panel strength. May shrink, remove, warn, or block unsafe geometry depending on settings.

### Save Material

> Rearranges panels on stock sheets to reduce waste. Useful for manufacturing exports, but panel order may no longer match the facade layout.

## Recommended Implementation Plan

### Phase 1: Strategy Interface

Create a halftone strategy interface:

```python
class HalftoneStrategy:
    def generate(self, image, panels, config) -> list[CandidateHole]:
        ...
```

Then implement:

- `GridVariableSizeStrategy`
- `BlueNoisePhotoStrategy`
- `FixedHoleToneStrategy`

### Phase 2: Shared Constraint Engine

Create a post-processing validator:

```python
class ConstraintValidator:
    def validate(self, candidates, panels, config) -> ValidationResult:
        ...
```

The validator should return:

- accepted holes
- rejected holes
- warnings
- per-panel statistics
- open area ratios
- local density violations

### Phase 3: User Mode Selector

Add UI controls:

- mode dropdown
- auto select toggle
- lock mode toggle
- fabrication safety toggle
- safety response dropdown
- info hint per mode

### Phase 4: Production Export Gate

Before SVG/DXF export:

1. Rebuild using full-quality settings.
2. Run constraint validation.
3. If blocking violations exist, stop export.
4. Show clear report by panel.

### Phase 5: Sheet Nesting

Add real nesting as a separate export/layout feature:

- start with MaxRects for rectangular stock sheets
- later add polygon nesting for true relief outlines

## Recommended Defaults

| Situation | Default |
| --- | --- |
| Live preview | Balanced |
| Fast preview enabled | Balanced with reduced resolution |
| Photo/gradient image | Smooth Photo |
| Punch stock type | Exact Tone |
| Final SVG/DXF export | Current selected mode + Production Safe validation |
| Sheet manufacturing export | Save Material nesting |

## Final Recommendation

Use multiple modes, but implement them through one shared strategy pipeline. Do not hard-code separate end-to-end pipelines for every algorithm.

The best structure is:

```text
Mode selector
    -> halftone strategy
    -> shared constraint validator
    -> shared panel assignment
    -> shared preview/export/render
```

Automatic switching is valid and useful, especially for non-technical users. However, it must be optional. The user should always be able to:

- disable automatic switching
- manually choose a mode
- lock the selected mode
- read a short pros/cons hint before choosing

This gives beginners safe defaults while preserving expert control.
