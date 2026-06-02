# Halftone System Implementation Plan

This plan converts client requests and the recommendations from [algorithm-enhancements.md](/abs/path/D:/HalfTone/Halftone/docs/algorithm-enhancements.md) into an implementation roadmap for engineering, QA, and product.

## Objectives

1. Implement multiple halftone generation modes with a shared pipeline.
2. Add automatic algorithm selection with optional manual override and lock.
3. Introduce a full fabrication safety validation layer.
4. Preserve current behavior as a stable fallback path.
5. Prepare for real sheet nesting beyond simple row/column layout.

## Scope

In scope:

- mode architecture and selector
- `Balanced`, `Smooth Photo`, `Exact Tone`, and `Production Safe` behavior
- constraints checking and safety response policy
- export gate for SVG/DXF
- user-facing naming, hints, and controls
- telemetry and quality benchmarking

Out of scope for first delivery:

- full irregular polygon nesting productionization
- cloud/distributed optimization
- multi-material structural simulation

## Guiding Decisions

1. Use one shared pipeline with interchangeable strategy modules.
2. Keep automatic switching enabled by default for non-expert users.
3. Always allow manual override and explicit mode locking.
4. Run safety validation as a common post-process stage, not a separate codebase.
5. Release in phases with feature flags and compatibility fallback.

## Current System Baseline

Current pipeline already provides:

- facade image fit and crop
- panel grid generation
- per-cell tone-to-size mapping
- shape assignment
- preview rendering
- SVG/DXF export
- 3D viewer geometry generation

Key limitations to address:

- regular-grid artifacts in photographic content
- limited tone accuracy when hole sizes are fixed
- missing production-grade constraints validation
- no true material-optimization nesting mode

## Target Architecture

```mermaid
flowchart LR
    A["Input Config + Image"] --> B["Mode Resolver (Auto/Manual/Locked)"]
    B --> C["Halftone Strategy"]
    C --> D["Candidate Hole Set"]
    D --> E["Constraint Validator"]
    E --> F["Safety Response Engine"]
    F --> G["Panel Assignment"]
    G --> H["Preview Renderer"]
    G --> I["SVG/DXF Export"]
    G --> J["3D Scene Builder"]
    E --> K["Validation Report + Metrics"]
```

## Mode Matrix

| Mode | Internal strategy | Primary quality target | Primary risk |
| --- | --- | --- | --- |
| Balanced | Grid variable-size | Speed and predictability | Grid texture in gradients |
| Smooth Photo | Blue-noise / void-cluster | Visual smoothness and natural gradients | Slower runtime |
| Exact Tone | Fixed-hole dithering / error diffusion | Tone fidelity with fixed tooling | Local texture and higher dot count |
| Production Safe | Any strategy + strict validation | Manufacturing safety | Hole reduction and stricter export outcomes |

## Auto Switch Policy

Automatic selection rules:

1. If fixed tool catalog or punch-only profile is selected, choose `Exact Tone`.
2. If source image appears photo-gradient dominant, choose `Smooth Photo`.
3. If fast preview is enabled, choose `Balanced`.
4. If final production export is requested, apply `Production Safe` validator profile.

Manual controls:

- `Auto Select` toggle
- `Lock Current Mode` toggle
- `Mode` selector
- `Fabrication Safety` toggle
- `Safety Response` selector: `Warn`, `Auto-Shrink`, `Auto-Remove`, `Fail`

## Work Breakdown Structure

## Phase 0: Foundation and Guardrails

Deliverables:

- feature flags for mode system
- baseline metrics capture
- compatibility tests for existing outputs

Implementation tasks:

1. Add a `halftone_mode` and `mode_resolution` field to runtime config.
2. Add a no-op strategy wrapper that routes to current behavior.
3. Snapshot current reference outputs for regression checks.

Acceptance criteria:

- existing preview/export outputs match baseline when new features are disabled
- no breaking changes in current UX path

## Phase 1: Strategy Interface and Refactor

Deliverables:

- strategy interface
- strategy registry
- mode resolver service

Implementation tasks:

1. Introduce `HalftoneStrategy` interface.
2. Implement `GridVariableSizeStrategy` as the default adapter over current logic.
3. Add `ModeResolver` that returns effective mode based on auto/manual/lock state.
4. Normalize strategy result format into a shared `CandidateHole` model.

Data model additions:

- `CandidateHole`
- `HalftoneRunReport`
- `ModeDecisionTrace`

Acceptance criteria:

- current `Balanced` behavior remains equivalent
- mode choice is explicit and logged
- preview and export consume shared strategy output

## Phase 2: Smooth Photo Strategy

Deliverables:

- blue-noise or void-and-cluster generator
- smooth photo configuration profile

Implementation tasks:

1. Build a candidate sampler with minimum spacing constraints.
2. Derive density/size from local tone map.
3. Add deterministic seeding for reproducible outputs.
4. Add performance guard for preview mode resolution.

Quality checks:

- visual comparison set with gradients and portraits
- runtime benchmark against Balanced mode

Acceptance criteria:

- visibly reduced grid artifacts on gradient test set
- acceptable preview runtime with quality scaling

## Phase 3: Exact Tone Strategy

Deliverables:

- fixed-hole tone pipeline
- ordered dithering and/or error diffusion implementation

Implementation tasks:

1. Add fixed tool profile support: one-size and discrete-size catalogs.
2. Implement tone-to-hole-count logic by open-area target.
3. Add ordered dithering path for speed and stability.
4. Add optional error-diffusion path for higher tone fidelity.

Quality checks:

- tone reproduction error metrics
- punch-tool compliance checks

Acceptance criteria:

- generated holes honor tool catalog limits
- measured open-area approximation stays within defined tolerance

## Phase 4: Constraint Validator and Safety Responses

Deliverables:

- shared validation engine
- configurable safety policy
- validation report model and UI surfaces

Validation checks:

1. hole-to-hole minimum web distance
2. edge and bend keepout
3. mounting keepout
4. kerf-adjusted geometry checks
5. min/max process-specific hole limits
6. per-panel and local open-area ratio limits
7. shape validity and non-self-intersection
8. relief profile intersection checks

Safety response policies:

- `Warn`: keep geometry, report issues
- `Auto-Shrink`: reduce sizes where valid
- `Auto-Remove`: remove unsafe holes
- `Fail`: block export with actionable report

Acceptance criteria:

- each rule emits deterministic pass/fail results
- response policy is applied consistently
- report identifies panel, rule, and offending geometry count

## Phase 5: UI and UX Integration

Deliverables:

- mode controls
- info hints with pros/cons
- validation summary panel

Implementation tasks:

1. Add mode selector and auto/lock controls to configuration UI.
2. Add short plain-language hints for each mode.
3. Display effective mode and decision reason when auto is enabled.
4. Add validation status badges in preview/export views.

Acceptance criteria:

- users can always force manual mode
- users can always disable auto switching
- users can understand tradeoffs from hints without reading technical docs

## Phase 6: Export Gate and Production Policy

Deliverables:

- hard export gate for production profile
- warning-only gate for design profile

Implementation tasks:

1. Add `pre_export_validate()` step for SVG and DXF.
2. Enforce `Fail` policy for production profile exports.
3. Attach report artifact to export session metadata.

Acceptance criteria:

- unsafe exports are blocked when policy requires it
- warning and strict profiles are both available

## Phase 7: Nesting Enhancements

Deliverables:

- `Save Material` mode (rectangular packing)
- optional `Advanced Nesting` prototype track

Implementation tasks:

1. Implement MaxRects or Guillotine sheet packing for panel rectangles.
2. Add stock sheet catalog support and spacing/kerf margin inputs.
3. Keep original facade order metadata for traceability.

Stretch tasks:

- irregular profile nesting with no-fit polygon approach

Acceptance criteria:

- improved material utilization versus simple grid baseline
- export includes panel-to-sheet placement map

## Data Contracts

## Configuration Additions

Required new config fields:

- `mode_selected`
- `mode_effective`
- `auto_select_enabled`
- `mode_lock_enabled`
- `safety_enabled`
- `safety_policy`
- `tool_catalog`
- `kerf_mm`
- `min_web_mm`
- `edge_clearance_mm`
- `max_open_area_ratio`
- `max_local_open_area_ratio`

## Reporting Artifacts

Create machine-readable output:

- `halftone_run_report.json`
- `validation_report.json`
- `mode_decision_trace.json`

These should include timestamps, effective mode, rule outcomes, and summary counts.

## QA and Validation Plan

Test suites:

1. Unit tests:
   - mode resolution logic
   - strategy output validity
   - each safety rule
2. Golden tests:
   - expected SVG/DXF snapshots
   - fixed seed consistency checks
3. Performance tests:
   - preview latency per mode
   - export runtime at representative panel counts
4. Integration tests:
   - end-to-end preview to export with each policy mode

Visual benchmark set:

- facade gradients
- high-detail portraits
- geometric patterns
- mixed brightness architectural photos

## Metrics and Success Criteria

Track:

- preview time per frame per mode
- export generation time
- percentage of blocked unsafe exports
- average validation violations per project
- material utilization improvement for nesting mode
- manual override rate from auto-selected mode

Success targets:

1. `Balanced` mode stays within current runtime envelope.
2. `Smooth Photo` reduces visible grid artifacts in benchmark set.
3. `Exact Tone` honors tool constraints with low tone-error.
4. `Production Safe` catches and reports unsafe geometry before export.
5. `Save Material` improves utilization over simple layout baseline.

## Rollout Strategy

1. Internal flag-only release:
   - engineering and QA only
2. Beta release:
   - selected users with report collection
3. General release:
   - auto mode enabled by default
   - manual and lock controls visible
4. Post-release optimization:
   - tune thresholds
   - tune auto-selection heuristics

Rollback plan:

- keep legacy pipeline path callable via feature flag
- preserve compatibility for existing project files

## Risks and Mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Smooth Photo runtime too slow | poor UX in preview | quality scaling and preview-resolution caps |
| Exact Tone artifacts are visually harsh | user dissatisfaction | offer ordered and diffusion variants with hints |
| Safety checks produce too many false positives | export frustration | per-rule diagnostics and tunable thresholds |
| Auto switch feels unpredictable | trust loss | show decision reason and allow mode lock |
| Nesting reorders panels confusingly | production errors | keep stable IDs and placement map export |

## Team Plan and Ownership

Recommended ownership split:

1. Core algorithm team:
   - strategy implementations and mode resolver
2. Geometry/safety team:
   - validator rules and safety response engine
3. UI/UX team:
   - controls, hints, report presentation
4. Export/render team:
   - shared output integration and export gate
5. QA/performance team:
   - visual baselines and benchmark automation

## Milestones

1. M1: Strategy refactor complete, Balanced parity proven.
2. M2: Smooth Photo mode available behind flag.
3. M3: Exact Tone mode with tool catalog support.
4. M4: Full validator and safety response policies.
5. M5: UI/UX controls and reporting complete.
6. M6: Production export gate enabled.
7. M7: Rectangular sheet nesting released.

## Immediate Next Actions

1. Create `HalftoneStrategy` and `ModeResolver` skeletons.
2. Add configuration schema updates and migration handling.
3. Add baseline golden test set for current outputs.
4. Implement validator scaffolding with one rule (`min_web`) first.
5. Integrate effective mode reporting into preview logs.

## Definition of Done

This implementation is done when:

1. all four mode behaviors are available and test-covered
2. automatic and manual switching both work with lock support
3. fabrication safety is enforced according to policy
4. exports are gated by validation in production profile
5. user-facing mode hints explain quality/performance tradeoffs clearly
6. legacy path remains available for controlled fallback
