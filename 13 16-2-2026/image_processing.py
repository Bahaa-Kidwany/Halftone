from PIL import Image, ImageOps


def meters_to_mm(m: float) -> float:
    return m * 1000.0


def mm_to_m(mm: float) -> float:
    return mm / 1000.0


def meters_to_pixels(m: float, dpi: float) -> int:
    mm = meters_to_mm(m)
    inches = mm / 25.4
    return int(round(inches * dpi))


def load_and_fit_image_to_facade(
    image_path: str,
    facade_w_m: float,
    facade_h_m: float,
    dpi: float,
    offset_x_m: float = 0.0,
    offset_y_m: float = 0.0,
    fit_mode: str = "Stretch/Squeeze",
) -> Image.Image:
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

    img = Image.open(image_path)
    img = ImageOps.exif_transpose(img)
    img = img.convert("L")

    facade_w_px = meters_to_pixels(facade_w_m, dpi)
    facade_h_px = meters_to_pixels(facade_h_m, dpi)
    if facade_w_px <= 0 or facade_h_px <= 0:
        raise ValueError("Facade pixel size is invalid. Check facade size and DPI.")

    mode = str(fit_mode or "Stretch/Squeeze").strip().lower()
    if mode in {"stretch", "stretch/squeeze", "squeeze", "stretch and squeeze"}:
        return img.resize((facade_w_px, facade_h_px), Image.LANCZOS)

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

    return img_scaled.crop((int(left), int(top), int(right), int(bottom)))
