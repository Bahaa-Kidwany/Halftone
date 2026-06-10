from typing import List, Literal

import math
from PIL import Image

from image_processing import meters_to_pixels
from panels import PanelData, HalftoneShape
from preview_performance import GrayImageSampler

CurveType = Literal["linear", "gamma", "s_curve"]
GridMode = Literal["square", "staggered"]
ShapeStrategy = Literal["single", "by_brightness", "random"]
SHAPE_SEQUENCE = ("circle", "square", "diamond", "triangle", "hexagon", "star")


def _clamp(v: float, v_min: float, v_max: float) -> float:
    return max(v_min, min(v_max, v))


class OperationCancelled(RuntimeError):
    pass


def _cancel_requested(cancelled) -> bool:
    if cancelled is None:
        return False
    if callable(cancelled):
        return bool(cancelled())
    return bool(cancelled)


def gray_to_normalized(g: float) -> float:
    """
    يحوّل قيمة الرمادي من [0..255] إلى [0..1].
    0 = أسود، 1 = أبيض.
    """
    g = _clamp(g, 0.0, 255.0)
    return g / 255.0


def apply_tone_curve(
    t: float,
    curve_type: CurveType = "linear",
    gamma: float = 1.0,
) -> float:
    """
    يطبق منحنى نغمي بسيط على قيمة t في المدى [0..1].

    - linear: بدون تغيير.
    - gamma: t^(1/gamma) (لو gamma > 1 يبقى الغامق أغمق).
    - s_curve: منحنى S بسيط باستخدام دالة لوجيستيّة تقريبية.
    """
    t = _clamp(t, 0.0, 1.0)

    if curve_type == "linear":
        return t

    if curve_type == "gamma":
        gamma = max(0.01, gamma)
        return math.pow(t, 1.0 / gamma)

    if curve_type == "s_curve":
        # منحنى S بسيط حول 0.5
        k = 6.0  # كل ما يكبر k المنحنى يزيد حدة
        return 1.0 / (1.0 + math.exp(-k * (t - 0.5)))

    # fallback
    return t


def gray_to_size(
    g: float,
    min_size_m: float,
    max_size_m: float,
    dark_big: bool = True,
    curve_type: CurveType = "linear",
    gamma: float = 1.0,
) -> float:
    """
    يحوّل قيمة الرمادي لحجم فتحة (متر) بين min_size_m و max_size_m
    مع دعم منحنيات مختلفة.
    """
    t = gray_to_normalized(g)
    t = apply_tone_curve(t, curve_type=curve_type, gamma=gamma)

    if dark_big:
        # 0 (أسود) -> max_size, 1 (أبيض) -> min_size
        size = max_size_m - t * (max_size_m - min_size_m)
    else:
        # 0 (أسود) -> min_size, 1 (أبيض) -> max_size
        size = min_size_m + t * (max_size_m - min_size_m)

    return _clamp(size, min_size_m, max_size_m)


def _generate_grid_indices_square(
    width_px: int,
    height_px: int,
    cell_w_px: int,
    cell_h_px: int,
):
    """
    شبكة مربعات عادية.
    """
    for row_start in range(0, height_px, cell_h_px):
        for col_start in range(0, width_px, cell_w_px):
            yield row_start, col_start


def _generate_grid_indices_staggered(
    width_px: int,
    height_px: int,
    cell_w_px: int,
    cell_h_px: int,
):
    """
    شبكة متزحزحة (staggered) بين كل صف والتالي.
    """
    for row_idx, row_start in enumerate(range(0, height_px, cell_h_px)):
        col_offset = 0
        if row_idx % 2 == 1:
            col_offset = cell_w_px // 2

        col = 0
        while True:
            col_start = col * cell_w_px + col_offset
            if col_start >= width_px:
                break
            yield row_start, col_start
            col += 1


def _choose_shape_type(
    g: float,
    base_shape: str,
    strategy: ShapeStrategy = "single",
) -> str:
    """
    يحدد نوع الشكل النهائي حسب الاستراتيجية المختارة.
    """
    s = base_shape.lower()

    if strategy == "single":
        return s

    # تقسيم بسيط لـ 3 رينجات: غامق - متوسط - فاتح
    t = gray_to_normalized(g)

    if strategy == "by_brightness":
        if t < 0.33:
            return "circle"  # غامق
        elif t < 0.66:
            return "square"  # متوسط
        else:
            return "diamond"  # فاتح

    if strategy == "random":
        # random بسيط بدون استيراد random خارجي (اعتمادًا على القيمة نفسها)
        # هاش بسيط من قيمة الجراي
        r = (int(g * 137) + 53) % 100
        idx = min(len(SHAPE_SEQUENCE) - 1, int(r * len(SHAPE_SEQUENCE) / 100))
        return SHAPE_SEQUENCE[idx]

    return s


def _inside_edge_margin(
    panel: PanelData,
    cx_m: float,
    cy_m: float,
    half_size_m: float,
    edge_margin_m: float,
) -> bool:
    """
    يتحقق إن الفتحة بالكامل جوه net_rect مع مارجن إضافي من الحواف.
    """
    net = panel.net_rect

    left_ok = (cx_m - half_size_m) >= (net.x_m + edge_margin_m)
    right_ok = (cx_m + half_size_m) <= (net.x_m + net.w_m - edge_margin_m)
    top_ok = (cy_m - half_size_m) >= (net.y_m + edge_margin_m)
    bottom_ok = (cy_m + half_size_m) <= (net.y_m + net.h_m - edge_margin_m)

    return left_ok and right_ok and top_ok and bottom_ok


def generate_halftone_for_facade(
    facade_img: Image.Image,
    facade_w_m: float,
    facade_h_m: float,
    dpi: float,
    cell_size_m: float,
    min_size_m: float,
    max_size_m: float,
    dark_big: bool,
    shape_type: str,
    panels: List[PanelData],
    curve_type: CurveType = "linear",
    gamma: float = 1.0,
    grid_mode: GridMode = "square",
    shape_strategy: ShapeStrategy = "single",
    edge_margin_m: float = 0.0,
    size_step_mm: float = 0.0,
    solid_threshold: float = 1.0,
    cancelled=None,
    image_sampler: GrayImageSampler | None = None,
) -> None:
    """
    يبني الهالف تون على كامل الواجهة، ويملأ panel.shapes لكل لوح.

    - curve_type/gamma: تتحكم في شكل منحنى الحجم مقابل درجة الرمادي.
    - grid_mode: مربع عادي أو شبكة متزحزحة.
    - shape_strategy: شكل ثابت، حسب السطوع، أو شبه عشوائي.
    - edge_margin_m: مسافة أمان إضافية من حافة net_rect.
    - solid_threshold: قيمة بين 0..1، أعلى منها لا تُرسم ثقوب (مصمت).
      1.0 = لا إلغاء، 0.8 مثلاً يعني أعلى 20% من التدرج مصمت.
    """
    if facade_w_m <= 0 or facade_h_m <= 0:
        raise ValueError("Facade width/height must be greater than 0.")
    if dpi <= 0:
        raise ValueError("DPI must be greater than 0.")
    if cell_size_m <= 0:
        raise ValueError("Cell size must be greater than 0.")
    if min_size_m < 0 or max_size_m <= 0 or min_size_m > max_size_m:
        raise ValueError("Invalid min/max size range.")
    if edge_margin_m < 0:
        raise ValueError("Edge margin must be 0 or greater.")

    facade_w_px, facade_h_px = facade_img.size

    cell_w_px = max(1, meters_to_pixels(cell_size_m, dpi))
    cell_h_px = cell_w_px

    sampler = image_sampler or GrayImageSampler(facade_img)

    if grid_mode == "staggered":
        grid_iter = _generate_grid_indices_staggered(
            facade_w_px, facade_h_px, cell_w_px, cell_h_px
        )
    else:
        grid_iter = _generate_grid_indices_square(
            facade_w_px, facade_h_px, cell_w_px, cell_h_px
        )

    # نسب تحويل البكسل -> متر على محور X/Y
    px_to_m_x = facade_w_m / float(facade_w_px)
    px_to_m_y = facade_h_m / float(facade_h_px)

    solid_threshold = _clamp(solid_threshold, 0.0, 1.0)

    for row_start, col_start in grid_iter:
        if _cancel_requested(cancelled):
            raise OperationCancelled("Halftone generation canceled")
        row_end = min(facade_h_px, row_start + cell_h_px)
        col_end = min(facade_w_px, col_start + cell_w_px)

        if row_end <= row_start or col_end <= col_start:
            continue

        g = sampler.mean(col_start, row_start, col_end, row_end)

        # تطبيق عتبة المصمت
        t_norm = gray_to_normalized(g)
        if solid_threshold < 1.0 and t_norm >= solid_threshold:
            # هذه المنطقة تُعتبر مصمتة: لا نضيف فتحة
            continue

        # مركز الخلية بالبكسل
        cx_px = (col_start + col_end) / 2.0
        cy_px = (row_start + row_end) / 2.0

        # تحويل للمتر
        cx_m = cx_px * px_to_m_x
        cy_m = cy_px * px_to_m_y

        size_m = gray_to_size(
            g,
            min_size_m=min_size_m,
            max_size_m=max_size_m,
            dark_big=dark_big,
            curve_type=curve_type,
            gamma=gamma,
        )

        # Quantize size to fixed step (mm) لو متفعّل.
        # IMPORTANT: quantization is anchored to min_size_m so
        # a range like 3..20 mm with step 2 gives 3,5,7,... not 2,4,6,...
        if size_step_mm > 0.0:
            step_m = size_step_mm / 1000.0
            if step_m > 0.0:
                steps_from_min = round((size_m - min_size_m) / step_m)
                size_m = min_size_m + steps_from_min * step_m
                size_m = _clamp(size_m, min_size_m, max_size_m)

        if size_m <= 0.0:
            continue

        half_size_m = size_m / 2.0

        # تحديد اللوح الذي يحتوي النقطة
        for panel in panels:
            if not panel.net_rect.contains_point(cx_m, cy_m):
                continue

            # التحقق من مارجن الحواف
            if edge_margin_m > 0.0:
                if not _inside_edge_margin(panel, cx_m, cy_m, half_size_m, edge_margin_m):
                    continue

            final_shape_type = _choose_shape_type(
                g,
                base_shape=shape_type,
                strategy=shape_strategy,
            )

            panel.shapes.append(
                HalftoneShape(cx_m, cy_m, size_m, final_shape_type)
            )

            break
