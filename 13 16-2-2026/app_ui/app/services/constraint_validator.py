from __future__ import annotations

from dataclasses import dataclass, field
from math import floor, pi, sqrt


@dataclass(slots=True)
class ValidationIssue:
    rule: str
    panel_row: int
    panel_col: int
    message: str
    shape_ids: list[int] = field(default_factory=list)


@dataclass(slots=True)
class ValidationResult:
    policy: str
    violations: list[ValidationIssue] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    removed_count: int = 0
    shrunk_count: int = 0
    blocked: bool = False


def _cancel_requested(cancelled) -> bool:
    if cancelled is None:
        return False
    if callable(cancelled):
        return bool(cancelled())
    return bool(cancelled)


def _check_cancelled(cancelled) -> None:
    if _cancel_requested(cancelled):
        raise RuntimeError("Safety validation canceled")


def _shape_radius_m(shape, kerf_m: float) -> float:
    return max(0.0, (float(shape.size_m) + max(0.0, kerf_m)) * 0.5)


def _mount_radius_m(feature) -> float:
    ft = str(feature.feature_type).lower()
    if ft == "hole":
        return max(0.0, float(feature.diameter_m) * 0.5)
    if ft == "slot":
        return max(0.0, float(feature.slot_l_m) * 0.5, float(feature.slot_w_m) * 0.5)
    if ft == "l_slot":
        return max(0.0, float(feature.l_length_m) * 0.5, float(feature.l_width_m) * 0.5)
    return max(0.0, float(feature.tab_w_m) * 0.5, float(feature.tab_h_m) * 0.5)


def _violations_for_panel(panel, cfg, cancelled=None) -> list[ValidationIssue]:
    out: list[ValidationIssue] = []
    shapes = panel.shapes
    net = panel.net_rect
    min_web_m = max(0.0, float(cfg.safety_min_web_m))
    keepout_m = max(0.0, float(cfg.safety_mount_keepout_m))
    kerf_m = max(0.0, float(cfg.safety_kerf_m))
    edge_clear_m = max(0.0, float(cfg.edge_margin_m))

    # Edge and size checks.
    for shape_index, s in enumerate(shapes):
        if shape_index % 256 == 0:
            _check_cancelled(cancelled)
        sid = id(s)
        r = _shape_radius_m(s, kerf_m)
        left_ok = (s.x_m - r) >= (net.x_m + edge_clear_m)
        right_ok = (s.x_m + r) <= (net.x_m + net.w_m - edge_clear_m)
        top_ok = (s.y_m - r) >= (net.y_m + edge_clear_m)
        bottom_ok = (s.y_m + r) <= (net.y_m + net.h_m - edge_clear_m)
        if not (left_ok and right_ok and top_ok and bottom_ok):
            out.append(
                ValidationIssue(
                    rule="edge_clearance",
                    panel_row=panel.row,
                    panel_col=panel.col,
                    message="Hole breaches edge clearance/net boundary.",
                    shape_ids=[sid],
                )
            )

        if s.size_m < 0.0:
            out.append(
                ValidationIssue(
                    rule="invalid_size",
                    panel_row=panel.row,
                    panel_col=panel.col,
                    message="Negative hole size.",
                    shape_ids=[sid],
                )
            )

    # Hole spacing check. Spatial buckets preserve the exact distance test
    # while avoiding an O(n^2) scan for dense previews.
    radii = [_shape_radius_m(shape, kerf_m) for shape in shapes]
    max_radius_m = max(radii, default=0.0)
    bucket_size_m = max(1e-9, (2.0 * max_radius_m) + min_web_m)
    buckets: dict[tuple[int, int], list[int]] = {}
    for i, a in enumerate(shapes):
        if i % 256 == 0:
            _check_cancelled(cancelled)
        bucket_x = floor(float(a.x_m) / bucket_size_m)
        bucket_y = floor(float(a.y_m) / bucket_size_m)
        ra = radii[i]
        for offset_y in (-1, 0, 1):
            for offset_x in (-1, 0, 1):
                candidate_ids = buckets.get(
                    (bucket_x + offset_x, bucket_y + offset_y),
                    (),
                )
                for j in candidate_ids:
                    b = shapes[j]
                    rb = radii[j]
                    dx = float(a.x_m) - float(b.x_m)
                    dy = float(a.y_m) - float(b.y_m)
                    d = sqrt(dx * dx + dy * dy)
                    if d + 1e-12 < (ra + rb + min_web_m):
                        out.append(
                            ValidationIssue(
                                rule="min_web",
                                panel_row=panel.row,
                                panel_col=panel.col,
                                message="Hole spacing below minimum web distance.",
                                shape_ids=[id(b), id(a)],
                            )
                        )
        buckets.setdefault((bucket_x, bucket_y), []).append(i)

    # Mounting keepout check.
    if keepout_m > 0.0 and getattr(panel, "mount_features", None):
        for shape_index, s in enumerate(shapes):
            if shape_index % 256 == 0:
                _check_cancelled(cancelled)
            sid = id(s)
            rs = _shape_radius_m(s, kerf_m)
            for m in panel.mount_features:
                rm = _mount_radius_m(m)
                dx = float(s.x_m) - float(m.cx_m)
                dy = float(s.y_m) - float(m.cy_m)
                d = sqrt(dx * dx + dy * dy)
                if d + 1e-12 < (rs + rm + keepout_m):
                    out.append(
                        ValidationIssue(
                            rule="mount_keepout",
                            panel_row=panel.row,
                            panel_col=panel.col,
                            message="Hole overlaps mounting keepout zone.",
                            shape_ids=[sid],
                        )
                    )

    # Panel open-area ratio.
    net_area = max(1e-12, float(net.w_m) * float(net.h_m))
    open_area = 0.0
    for shape_index, s in enumerate(shapes):
        if shape_index % 256 == 0:
            _check_cancelled(cancelled)
        r = _shape_radius_m(s, kerf_m)
        open_area += pi * r * r
    ratio = open_area / net_area
    if ratio > max(0.0, float(cfg.safety_max_open_area_ratio)) + 1e-12:
        out.append(
            ValidationIssue(
                rule="open_area_ratio",
                panel_row=panel.row,
                panel_col=panel.col,
                message=f"Open area ratio {ratio:.3f} exceeds max {cfg.safety_max_open_area_ratio:.3f}.",
                shape_ids=[id(s) for s in shapes],
            )
        )

    return out


def _evaluate_all(panels: list, cfg, cancelled=None) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    for panel in panels:
        _check_cancelled(cancelled)
        issues.extend(_violations_for_panel(panel, cfg, cancelled))
    return issues


def _remove_by_shape_ids(panels: list, shape_ids: set[int], cancelled=None) -> int:
    removed = 0
    for panel in panels:
        keep = []
        for shape_index, s in enumerate(panel.shapes):
            if shape_index % 256 == 0:
                _check_cancelled(cancelled)
            if id(s) in shape_ids:
                removed += 1
                continue
            keep.append(s)
        panel.shapes = keep
    return removed


def _shrink_by_shape_ids(
    panels: list,
    shape_ids: set[int],
    factor: float = 0.9,
    cancelled=None,
) -> int:
    touched = 0
    for panel in panels:
        for shape_index, s in enumerate(panel.shapes):
            if shape_index % 256 == 0:
                _check_cancelled(cancelled)
            if id(s) in shape_ids:
                s.size_m = max(0.0, float(s.size_m) * factor)
                touched += 1
    return touched


def validate_and_apply(panels: list, cfg, cancelled=None) -> ValidationResult:
    policy = str(getattr(cfg, "safety_policy", "Warn") or "Warn")
    result = ValidationResult(policy=policy)

    if not bool(getattr(cfg, "safety_enabled", False)):
        return result

    _check_cancelled(cancelled)
    issues = _evaluate_all(panels, cfg, cancelled)
    if not issues:
        return result

    if policy == "Warn":
        result.violations = issues
        result.warnings = [f"{v.rule}: {v.message}" for v in issues[:120]]
        return result

    if policy == "Fail":
        result.violations = issues
        result.blocked = True
        result.warnings = [f"{v.rule}: {v.message}" for v in issues[:120]]
        return result

    if policy == "Auto-Remove":
        ids: set[int] = set()
        for v in issues:
            ids.update(v.shape_ids)
        result.removed_count = _remove_by_shape_ids(panels, ids, cancelled)
        result.violations = _evaluate_all(panels, cfg, cancelled)
        result.warnings = [f"Removed {result.removed_count} unsafe holes."]
        return result

    # Auto-Shrink fallback
    # Try iterative shrinking, then fall back to remove if still unresolved.
    pending = issues
    total_shrunk = 0
    for _ in range(6):
        ids: set[int] = set()
        for v in pending:
            ids.update(v.shape_ids)
        if not ids:
            break
        total_shrunk += _shrink_by_shape_ids(
            panels,
            ids,
            factor=0.9,
            cancelled=cancelled,
        )
        pending = _evaluate_all(panels, cfg, cancelled)
        if not pending:
            break
    result.shrunk_count = total_shrunk
    if pending:
        ids: set[int] = set()
        for v in pending:
            ids.update(v.shape_ids)
        result.removed_count = _remove_by_shape_ids(panels, ids, cancelled)
        pending = _evaluate_all(panels, cfg, cancelled)
    result.violations = pending
    result.warnings = [
        f"Shrunk {result.shrunk_count} holes.",
        f"Removed {result.removed_count} holes after shrink pass.",
    ]
    return result
