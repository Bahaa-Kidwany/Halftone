from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class PackedPlacement:
    x_m: float
    y_m: float
    rotated: bool


@dataclass(slots=True)
class PackingResult:
    placements: list[PackedPlacement]
    sheet_w_m: float
    sheet_h_m: float
    utilization_ratio: float
    packed_count: int
    failed: bool


def _try_shelf_pack(
    sizes: list[tuple[float, float]],
    sheet_w_m: float,
    sheet_h_m: float,
    allow_rotate: bool,
) -> tuple[list[PackedPlacement], bool]:
    placements: list[PackedPlacement] = [PackedPlacement(0.0, 0.0, False) for _ in sizes]
    x = 0.0
    y = 0.0
    shelf_h = 0.0
    for i, (w, h) in enumerate(sizes):
        placed = False
        choices = [(w, h, False)]
        if allow_rotate and abs(w - h) > 1e-12:
            choices.append((h, w, True))
        # Prefer orientation that fits current shelf.
        choices.sort(key=lambda t: (0 if x + t[0] <= sheet_w_m + 1e-12 else 1, t[1]))
        for ww, hh, rot in choices:
            if ww > sheet_w_m + 1e-12 or hh > sheet_h_m + 1e-12:
                continue
            if x + ww <= sheet_w_m + 1e-12:
                if y + hh <= sheet_h_m + 1e-12:
                    placements[i] = PackedPlacement(x_m=x, y_m=y, rotated=rot)
                    x += ww
                    shelf_h = max(shelf_h, hh)
                    placed = True
                    break
            # new shelf
            ny = y + shelf_h
            if ny + hh <= sheet_h_m + 1e-12:
                x = 0.0
                y = ny
                shelf_h = 0.0
                placements[i] = PackedPlacement(x_m=x, y_m=y, rotated=rot)
                x += ww
                shelf_h = max(shelf_h, hh)
                placed = True
                break
        if not placed:
            return placements, False
    return placements, True


def pack_panels_save_material(
    panels: list,
    spacing_m: float,
    sheet_w_m: float,
    sheet_h_m: float,
    allow_rotate: bool,
) -> PackingResult:
    if not panels:
        return PackingResult([], sheet_w_m, sheet_h_m, 0.0, 0, False)
    s = max(0.0, float(spacing_m))
    sizes = []
    base_area = 0.0
    for p in panels:
        w = max(0.0, float(p.gross_rect.w_m))
        h = max(0.0, float(p.gross_rect.h_m))
        base_area += w * h
        sizes.append((w + s, h + s))

    placements, ok = _try_shelf_pack(
        sizes=sizes,
        sheet_w_m=max(1e-9, float(sheet_w_m)),
        sheet_h_m=max(1e-9, float(sheet_h_m)),
        allow_rotate=bool(allow_rotate),
    )
    util = 0.0
    denom = max(1e-12, float(sheet_w_m) * float(sheet_h_m))
    util = max(0.0, min(1.0, base_area / denom))
    return PackingResult(
        placements=placements,
        sheet_w_m=float(sheet_w_m),
        sheet_h_m=float(sheet_h_m),
        utilization_ratio=util,
        packed_count=len(panels) if ok else 0,
        failed=not ok,
    )

