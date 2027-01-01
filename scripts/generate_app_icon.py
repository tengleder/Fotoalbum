"""Generate high-contrast PNG and multi-size Windows ICO icons for Fotoalbum."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ASSETS_DIR = PROJECT_ROOT / "assets"
ICON_SIZES: tuple[tuple[int, int], ...] = (
    (16, 16),
    (24, 24),
    (32, 32),
    (48, 48),
    (64, 64),
    (128, 128),
    (256, 256),
)


def render_icon_image(size: int = 512) -> Image.Image:
    """Render the Fotoalbum emblem on a transparent square RGBA canvas.

    Args:
        size: Master canvas width and height in pixels (supersampled).

    Returns:
        RGBA Pillow image ready for resizing and saving as PNG/ICO.
    """
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    # Outer ocean-blue album cover with subtle bottom bevel shadow.
    cover_margin = round(size * 0.06)
    cover_box = (
        cover_margin,
        cover_margin,
        size - cover_margin,
        size - cover_margin,
    )
    radius = round(size * 0.14)
    shadow_box = (
        cover_box[0],
        cover_box[1] + round(size * 0.025),
        cover_box[2],
        cover_box[3],
    )
    draw.rounded_rectangle(shadow_box, radius=radius, fill="#0f2557")
    draw.rounded_rectangle(cover_box, radius=radius, fill="#1e3a8a")

    # Brighter front cover overlay leaving a distinct album spine on the left.
    spine_width = round(size * 0.14)
    front_box = (
        cover_box[0] + spine_width,
        cover_box[1],
        cover_box[2],
        cover_box[3] - round(size * 0.025),
    )
    draw.rounded_rectangle(front_box, radius=radius, fill="#2563eb")
    draw.rectangle(
        (
            front_box[0],
            front_box[1],
            front_box[0] + radius,
            front_box[3],
        ),
        fill="#2563eb",
    )

    # Warm amber binding stripe between spine and cover.
    stripe_x0 = front_box[0] - round(size * 0.022)
    stripe_x1 = front_box[0] + round(size * 0.012)
    draw.rectangle(
        (
            stripe_x0,
            cover_box[1] + round(size * 0.05),
            stripe_x1,
            cover_box[3] - round(size * 0.06),
        ),
        fill="#f59e0b",
    )

    # Crisp white polaroid-style photo frame centered on the front cover.
    frame_left = front_box[0] + round(size * 0.085)
    frame_right = front_box[2] - round(size * 0.085)
    frame_top = front_box[1] + round(size * 0.14)
    frame_bottom = front_box[3] - round(size * 0.13)
    draw.rounded_rectangle(
        (frame_left, frame_top, frame_right, frame_bottom),
        radius=round(size * 0.045),
        fill="#f8fafc",
    )

    # Photo viewport inside the white frame (slightly taller bottom border).
    pad = round(size * 0.042)
    bottom_pad = round(size * 0.105)
    pic_l = frame_left + pad
    pic_t = frame_top + pad
    pic_r = frame_right - pad
    pic_b = frame_bottom - bottom_pad
    pic_w = pic_r - pic_l
    pic_h = pic_b - pic_t

    sky_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    sky_draw = ImageDraw.Draw(sky_layer)
    # Sky backdrop.
    sky_draw.rectangle((pic_l, pic_t, pic_r, pic_b), fill="#bae6fd")
    sky_draw.rectangle(
        (pic_l, pic_t, pic_r, pic_t + round(pic_h * 0.52)),
        fill="#7dd3fc",
    )

    # Warm golden sun.
    sun_r = round(pic_w * 0.15)
    sun_cx = pic_l + round(pic_w * 0.72)
    sun_cy = pic_t + round(pic_h * 0.30)
    sky_draw.ellipse(
        (sun_cx - sun_r, sun_cy - sun_r, sun_cx + sun_r, sun_cy + sun_r),
        fill="#f59e0b",
    )

    # Back teal hill and front emerald hill.
    sky_draw.polygon(
        [
            (pic_l, pic_b),
            (pic_l, pic_t + round(pic_h * 0.70)),
            (pic_l + round(pic_w * 0.34), pic_t + round(pic_h * 0.42)),
            (pic_l + round(pic_w * 0.72), pic_t + round(pic_h * 0.76)),
            (pic_r, pic_t + round(pic_h * 0.62)),
            (pic_r, pic_b),
        ],
        fill="#0f766e",
    )
    sky_draw.polygon(
        [
            (pic_l, pic_b),
            (pic_l, pic_t + round(pic_h * 0.80)),
            (pic_l + round(pic_w * 0.56), pic_t + round(pic_h * 0.58)),
            (pic_r, pic_t + round(pic_h * 0.78)),
            (pic_r, pic_b),
        ],
        fill="#10b981",
    )

    # Mask the photo scene to clean rounded corners.
    mask = Image.new("L", (size, size), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle(
        (pic_l, pic_t, pic_r, pic_b),
        radius=round(size * 0.025),
        fill=255,
    )
    image.paste(sky_layer, (0, 0), mask)
    return image


def generate_icons(assets_dir: Path = DEFAULT_ASSETS_DIR) -> tuple[Path, Path]:
    """Generate ``fotoalbum.png`` (256x256) and multi-size ``fotoalbum.ico``.

    Args:
        assets_dir: Destination directory for generated icon assets.

    Returns:
        Tuple of ``(png_path, ico_path)``.
    """
    assets_dir.mkdir(parents=True, exist_ok=True)
    master = render_icon_image(size=512)
    png_image = master.resize((256, 256), Image.Resampling.LANCZOS)

    png_path = assets_dir / "fotoalbum.png"
    ico_path = assets_dir / "fotoalbum.ico"

    png_image.save(png_path, format="PNG")
    master.save(ico_path, format="ICO", sizes=list(ICON_SIZES))
    return png_path, ico_path


def main() -> int:
    """Generate app icon assets in ``assets/`` and print their paths."""
    png_path, ico_path = generate_icons()
    print(f"Generated {png_path} ({png_path.stat().st_size} bytes)")
    print(f"Generated {ico_path} ({ico_path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
