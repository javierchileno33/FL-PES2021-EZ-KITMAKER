"""Local photo-to-FL-2027-kit generator (2048x2048 UV projection from a jersey front photo)."""

import numpy as np
from PIL import Image, ImageFilter

from . import kit21


def _strip_background(img: Image.Image) -> tuple[Image.Image, np.ndarray]:
    """Remove uniform studio/white/grey background using corner colour distance."""
    rgba = img.convert("RGBA")
    arr = np.asarray(rgba, np.float32)
    h, w = arr.shape[:2]
    corners = np.concatenate([
        arr[:8, :8, :3].reshape(-1, 3),
        arr[:8, -8:, :3].reshape(-1, 3),
        arr[-8:, :8, :3].reshape(-1, 3),
        arr[-8:, -8:, :3].reshape(-1, 3),
    ], axis=0)
    bg = np.median(corners, axis=0)
    dist = np.linalg.norm(arr[:, :, :3] - bg, axis=2)
    alpha = arr[:, :, 3]
    fg = (dist > 26.0) & (alpha > 40)
    return rgba, fg


def _dominant_color(arr: np.ndarray, mask: np.ndarray) -> tuple[int, int, int]:
    pts = arr[mask][:, :3]
    if len(pts) == 0:
        return (200, 35, 40)
    med = np.median(pts, axis=0)
    return (int(med[0]), int(med[1]), int(med[2]))


def _torso_of(photo: Image.Image) -> Image.Image:
    """Central torso of a jersey photo (background stripped)."""
    rgba, fg = _strip_background(photo)
    ys, xs = np.where(fg)
    if len(ys) < 100:
        crop = rgba
    else:
        crop = rgba.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
    cw, ch = crop.size
    return crop.crop((int(cw * 0.23), int(ch * 0.04), int(cw * 0.77), ch))


def generate_kit_from_photos(
    photos: list[Image.Image],
    shorts_rgb: tuple[int, int, int] | None = None,
    socks_rgb: tuple[int, int, int] | None = None,
) -> Image.Image:
    """First photo = front (also gives sleeves and colours); an optional second photo = the back."""
    kit = generate_kit_from_photo(photos[0], shorts_rgb, socks_rgb)
    if len(photos) > 1:
        bx0, by0, bx1, by1 = kit21.REGIONS["back"]
        back = _torso_of(photos[1]).resize((bx1 - bx0, by1 - by0), Image.LANCZOS).rotate(180)
        kit.paste(back, (bx0, by0), back)
    return kit


def generate_kit_from_photo(
    photo: Image.Image,
    shorts_rgb: tuple[int, int, int] | None = None,
    socks_rgb: tuple[int, int, int] | None = None,
) -> Image.Image:
    """Project a front jersey photo onto the 2048x2048 Football Life 2027 kit UV layout."""
    rgba, fg = _strip_background(photo)
    arr = np.asarray(rgba, np.uint8)
    ys, xs = np.where(fg)
    if len(ys) < 100:
        x0, y0, x1, y1 = 0, 0, rgba.width, rgba.height
        base_rgb = (200, 35, 40)
    else:
        x0, x1 = int(xs.min()), int(xs.max()) + 1
        y0, y1 = int(ys.min()), int(ys.max()) + 1
        base_rgb = _dominant_color(arr, fg)

    crop = rgba.crop((x0, y0, x1, y1))
    cw, ch = crop.size
    kit = kit21.plain_kit(
        shirt_rgb=base_rgb,
        shorts_rgb=shorts_rgb or (240, 240, 245),
        socks_rgb=socks_rgb or base_rgb,
        accent_rgb=base_rgb,
    )

    # 1. Front torso: central 54% width of the jersey crop
    tx0, tx1 = int(cw * 0.23), int(cw * 0.77)
    torso = crop.crop((tx0, int(ch * 0.04), tx1, ch))
    fx0, fy0, fx1, fy1 = kit21.REGIONS["front"]
    front_resized = torso.resize((fx1 - fx0, fy1 - fy0), Image.LANCZOS)
    kit.paste(front_resized, (fx0, fy0), front_resized)

    # 2. Sponsor-free back synthesis (smooth median colour + upper/lower jersey texture)
    bx0, by0, bx1, by1 = kit21.REGIONS["back"]
    back_base = Image.new("RGBA", (bx1 - bx0, by1 - by0), (*base_rgb, 255))
    lower_band = torso.crop((0, int(torso.height * 0.65), torso.width, torso.height))
    lower_tile = lower_band.resize((bx1 - bx0, by1 - by0), Image.LANCZOS).filter(ImageFilter.GaussianBlur(6))
    back_img = Image.blend(back_base, lower_tile, 0.35).rotate(180)
    kit.paste(back_img, (bx0, by0))

    # 3. Sleeves: left & right outer 25% upper strips
    sh = int(ch * 0.48)
    sl_crop = crop.crop((0, 0, max(4, int(cw * 0.26)), max(4, sh))).rotate(90, expand=True)
    sr_crop = crop.crop((min(cw - 4, int(cw * 0.74)), 0, cw, max(4, sh))).rotate(-90, expand=True)

    sr = kit21.REGIONS["sleeve_right"]
    sr_r = sr_crop.resize((sr[2] - sr[0], sr[3] - sr[1]), Image.LANCZOS)
    kit.paste(sr_r, (sr[0], sr[1]), sr_r)

    sl = kit21.REGIONS["sleeve_left"]
    sl_r = sl_crop.resize((sl[2] - sl[0], sl[3] - sl[1]), Image.LANCZOS)
    kit.paste(sl_r, (sl[0], sl[1]), sl_r)

    return kit
