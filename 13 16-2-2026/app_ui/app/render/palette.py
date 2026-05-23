from __future__ import annotations

from PySide6 import QtGui


def build_palette_40(n: int = 40):
    if n <= 0:
        return [QtGui.QColor("#FFE600")]

    stops = [
        (0.00, QtGui.QColor(255, 230, 0)),
        (0.25, QtGui.QColor(255, 165, 0)),
        (0.50, QtGui.QColor(255, 64, 64)),
        (0.75, QtGui.QColor(150, 80, 220)),
        (1.00, QtGui.QColor(35, 90, 255)),
    ]

    def lerp_channel(a: int, b: int, t: float) -> int:
        return int(round(a + (b - a) * t))

    colors = []
    for i in range(n):
        t = i / max(1, n - 1)
        for s in range(len(stops) - 1):
            t0, c0 = stops[s]
            t1, c1 = stops[s + 1]
            if t <= t1 or s == len(stops) - 2:
                local_t = 0.0 if t1 <= t0 else (t - t0) / (t1 - t0)
                color = QtGui.QColor(
                    lerp_channel(c0.red(), c1.red(), local_t),
                    lerp_channel(c0.green(), c1.green(), local_t),
                    lerp_channel(c0.blue(), c1.blue(), local_t),
                )
                colors.append(color)
                break

    return colors


def size_to_bin_color(d_mm: float, min_mm: float, max_mm: float, palette):
    if max_mm <= min_mm + 1e-9:
        return palette[0], 0

    t = (d_mm - min_mm) / (max_mm - min_mm)
    t = max(0.0, min(1.0, t))
    idx = int(round(t * (len(palette) - 1)))
    return palette[idx], idx

