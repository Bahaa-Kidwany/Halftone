from __future__ import annotations

from dataclasses import dataclass
import warnings

from PIL import Image, ImageOps


DEFAULT_PREVIEW_MAX_PIXELS = int(Image.MAX_IMAGE_PIXELS or 89_478_485)


@dataclass(slots=True)
class ImageFitInfo:
    source_width_px: int
    source_height_px: int
    fitted_width_px: int
    fitted_height_px: int
    pixel_budget: int | None = None
    capped: bool = False
    decompression_bomb_threshold_exceeded: bool = False

    @property
    def source_pixels(self) -> int:
        return int(self.source_width_px) * int(self.source_height_px)

    @property
    def fitted_pixels(self) -> int:
        return int(self.fitted_width_px) * int(self.fitted_height_px)

    def summary(self) -> str:
        budget = "unlimited" if self.pixel_budget is None else f"{self.pixel_budget:,}"
        cap_text = "downscaled" if self.capped else "original-size"
        bomb_text = "decompression-bomb" if self.decompression_bomb_threshold_exceeded else "safe"
        return (
            f"source={self.source_pixels:,} px ({self.source_width_px}x{self.source_height_px}), "
            f"fitted={self.fitted_pixels:,} px ({self.fitted_width_px}x{self.fitted_height_px}), "
            f"budget={budget}, {cap_text}, {bomb_text}"
        )


def meters_to_mm(m: float) -> float:
    return m * 1000.0


def mm_to_m(mm: float) -> float:
    return mm / 1000.0


def meters_to_pixels(m: float, dpi: float) -> int:
    mm = meters_to_mm(m)
    inches = mm / 25.4
    return int(round(inches * dpi))


def compose_image_in_footprint(
    source: Image.Image,
    output_size: tuple[int, int],
    destination_rect: tuple[float, float, float, float],
    *,
    normalize_source: bool = True,
) -> Image.Image:
    """Resize and place an image inside a white, footprint-sized canvas."""
    output_w, output_h = (int(output_size[0]), int(output_size[1]))
    if output_w <= 0 or output_h <= 0:
        raise ValueError("Output width and height must be greater than 0.")

    x, y, width, height = (float(value) for value in destination_rect)
    resized_w = max(1, int(round(width)))
    resized_h = max(1, int(round(height)))
    left = int(round(x))
    top = int(round(y))
    right = left + resized_w
    bottom = top + resized_h

    canvas = Image.new("RGB", (output_w, output_h), "white")
    visible_left = max(0, left)
    visible_top = max(0, top)
    visible_right = min(output_w, right)
    visible_bottom = min(output_h, bottom)
    if visible_right <= visible_left or visible_bottom <= visible_top:
        return canvas

    prepared_source = (
        ImageOps.exif_transpose(source).convert("RGB")
        if normalize_source
        else (source if source.mode == "RGB" else source.convert("RGB"))
    )
    resized = prepared_source.resize(
        (resized_w, resized_h),
        Image.Resampling.LANCZOS,
    )
    source_box = (
        visible_left - left,
        visible_top - top,
        visible_right - left,
        visible_bottom - top,
    )
    canvas.paste(resized.crop(source_box), (visible_left, visible_top))
    return canvas


def load_and_fit_image_to_facade(
    image_path: str,
    facade_w_m: float,
    facade_h_m: float,
    dpi: float,
    offset_x_m: float = 0.0,
    offset_y_m: float = 0.0,
    fit_mode: str = "Stretch/Squeeze",
    max_pixels: int | None = None,
) -> tuple[Image.Image, ImageFitInfo]:
    """
    Load the source image and fit it into the target facade footprint.

    Fit modes:
    - Stretch/Squeeze: resize directly to the target footprint.
    - Crop: preserve aspect ratio, scale to cover the target footprint,
      then crop the centered window.
    """

    if facade_w_m <= 0 or facade_h_m <= 0:
        raise ValueError("Facade width/height must be greater than 0.")
    if dpi <= 0:
        raise ValueError("DPI must be greater than 0.")

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", Image.DecompressionBombWarning)
        img = Image.open(image_path)

    img = ImageOps.exif_transpose(img)
    source_w_px, source_h_px = img.size
    source_pixels = int(source_w_px) * int(source_h_px)
    decompression_bomb_threshold_exceeded = bool(
        getattr(Image, "MAX_IMAGE_PIXELS", None) is not None
        and source_pixels > int(Image.MAX_IMAGE_PIXELS)
    )

    img = img.convert("L")

    facade_w_px = meters_to_pixels(facade_w_m, dpi)
    facade_h_px = meters_to_pixels(facade_h_m, dpi)
    if facade_w_px <= 0 or facade_h_px <= 0:
        raise ValueError("Facade pixel size is invalid. Check facade size and DPI.")

    mode = str(fit_mode or "Stretch/Squeeze").strip().lower()
    if mode in {"stretch", "stretch/squeeze", "squeeze", "stretch and squeeze"}:
        fitted = img.resize((facade_w_px, facade_h_px), Image.LANCZOS)
    else:
        img_w_px, img_h_px = img.size

        # COVER scale.
        scale = max(facade_w_px / img_w_px, facade_h_px / img_h_px)

        new_w = int(round(img_w_px * scale))
        new_h = int(round(img_h_px * scale))
        img_scaled = img.resize((new_w, new_h), Image.LANCZOS)

        center_x_px = new_w // 2
        center_y_px = new_h // 2

        half_fw = facade_w_px // 2
        half_fh = facade_h_px // 2

        offset_x_px = meters_to_pixels(offset_x_m, dpi)
        offset_y_px = meters_to_pixels(offset_y_m, dpi)

        left = center_x_px - half_fw + offset_x_px
        top = center_y_px - half_fh + offset_y_px
        right = left + facade_w_px
        bottom = top + facade_h_px

        if left < 0:
            left = 0
            right = facade_w_px
        if top < 0:
            top = 0
            bottom = facade_h_px
        if right > new_w:
            right = new_w
            left = new_w - facade_w_px
        if bottom > new_h:
            bottom = new_h
            top = new_h - facade_h_px

        fitted = img_scaled.crop((int(left), int(top), int(right), int(bottom)))

    fitted_w_px, fitted_h_px = fitted.size
    fitted_pixels = int(fitted_w_px) * int(fitted_h_px)
    pixel_budget = max_pixels if max_pixels is not None else DEFAULT_PREVIEW_MAX_PIXELS
    decompression_bomb_threshold_exceeded = (
        decompression_bomb_threshold_exceeded
        or fitted_pixels > int(DEFAULT_PREVIEW_MAX_PIXELS)
    )

    info = ImageFitInfo(
        source_width_px=source_w_px,
        source_height_px=source_h_px,
        fitted_width_px=fitted_w_px,
        fitted_height_px=fitted_h_px,
        pixel_budget=pixel_budget,
        capped=False,
        decompression_bomb_threshold_exceeded=decompression_bomb_threshold_exceeded,
    )
    return fitted, info
