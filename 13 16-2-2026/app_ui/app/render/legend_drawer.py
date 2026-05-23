from __future__ import annotations

from PySide6 import QtGui


def draw_size_legend(
    scene,
    *,
    render_mode: str,
    size_mode_name: str,
    size_step_mm: float,
    discrete_counts: dict[float, int],
    bin_counts: list[int],
    palette,
    min_mm_ui: float,
    max_mm_ui: float,
    size_to_bin_color_fn,
) -> int:
    if render_mode != size_mode_name:
        return 0

    rect = scene.itemsBoundingRect()
    legend_x = rect.right() + 30
    legend_y = rect.top() + 20
    shown = 0

    if size_step_mm > 0:
        for d_mm in sorted(discrete_counts.keys()):
            cnt = discrete_counts[d_mm]
            color, _ = size_to_bin_color_fn(d_mm, min_mm_ui, max_mm_ui, palette)
            scene.addRect(
                legend_x, legend_y + shown * 18, 14, 14, QtGui.QPen(color), QtGui.QBrush(color)
            )
            d_label = f"{d_mm:.3f}".rstrip("0").rstrip(".")
            txt = f"{d_label} mm : {cnt}"
            titem = scene.addText(txt)
            font = titem.font()
            font.setPointSize(10)
            titem.setFont(font)
            titem.setPos(legend_x + 20, legend_y + shown * 18 - 2)
            shown += 1
        total_holes = sum(discrete_counts.values())
    else:
        step = (max_mm_ui - min_mm_ui) / max(1, len(palette))
        for i, color in enumerate(palette):
            cnt = bin_counts[i]
            if cnt == 0:
                continue
            lo = min_mm_ui + i * step
            hi = lo + step
            scene.addRect(
                legend_x, legend_y + shown * 18, 14, 14, QtGui.QPen(color), QtGui.QBrush(color)
            )
            txt = f"{lo:.2f}-{hi:.2f} mm : {cnt}"
            titem = scene.addText(txt)
            font = titem.font()
            font.setPointSize(10)
            titem.setFont(font)
            titem.setPos(legend_x + 20, legend_y + shown * 18 - 2)
            shown += 1
        total_holes = sum(bin_counts)

    total_item = scene.addText(f"Total holes: {total_holes}")
    font = total_item.font()
    font.setPointSize(11)
    total_item.setFont(font)
    total_item.setPos(legend_x, legend_y + (shown + 1) * 18)
    return total_holes

