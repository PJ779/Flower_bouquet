import math
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from bouquet_3d import SceneBuffer, build_scene, clamp


def _load_mono_font(font_size: int = 14) -> ImageFont.ImageFont:
    mac_fonts = [
        "/System/Library/Fonts/Menlo.ttc",
        "/System/Library/Fonts/SFNSMono.ttf",
        "/System/Library/Fonts/Monaco.ttf",
    ]
    for path in mac_fonts:
        if Path(path).exists():
            return ImageFont.truetype(path, font_size)
    return ImageFont.load_default()


def scene_to_image(
    scene: SceneBuffer,
    font: ImageFont.ImageFont,
    bg_color: tuple[int, int, int] = (14, 16, 20),
    default_fg: tuple[int, int, int] = (232, 236, 242),
    padding: int = 16,
    line_spacing: int = 2,
    colored: bool = True,
) -> Image.Image:
    bbox = font.getbbox("M")
    char_w = max(1, bbox[2] - bbox[0])
    char_h = max(1, bbox[3] - bbox[1])

    width = padding * 2 + scene.width * char_w
    height = padding * 2 + scene.height * (char_h + line_spacing)

    img = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(img)

    for y in range(scene.height):
        py = padding + y * (char_h + line_spacing)
        for x in range(scene.width):
            ch = scene.cbuf[y][x]
            if ch == " ":
                continue
            px = padding + x * char_w
            fill = (scene.rgbbuf[y][x] or default_fg) if colored else default_fg
            draw.text((px, py), ch, font=font, fill=fill)

    return img


def export_bouquet_gif(
    output_path: str | Path = "bouquet_3d.gif",
    frames: int = 48,
    hold_frames: int = 10,
    duration_ms: int = 80,
    font_size: int = 14,
    colored: bool = True,
) -> Path:
    num_flowers = 10
    start_times = [0.00, 0.12, 0.06, 0.20, 0.25, 0.10, 0.18, 0.30, 0.22, 0.35]
    speeds = [1.45, 1.30, 1.50, 1.35, 1.40, 1.55, 1.45, 1.60, 1.50, 1.55]

    font = _load_mono_font(font_size)
    total_steps = frames + hold_frames
    images: list[Image.Image] = []

    for i in range(total_steps):
        t = clamp(i / max(1, frames - 1))
        blooms = []
        for f in range(num_flowers):
            raw = clamp((t - start_times[f]) * speeds[f])
            blooms.append(raw * raw * (3.0 - 2.0 * raw))

        cam_yaw = 0.52
        scene = build_scene(blooms=blooms, cam_yaw=cam_yaw)
        images.append(scene_to_image(scene, font=font, colored=colored))

    out = Path(output_path)
    images[0].save(
        out,
        save_all=True,
        append_images=images[1:],
        duration=duration_ms,
        loop=0,
        optimize=False,
    )
    return out


def load_bouquet_gif(gif_path: str | Path) -> list[Image.Image]:
    loaded_frames: list[Image.Image] = []
    with Image.open(gif_path) as gif:
        n_frames = getattr(gif, "n_frames", 1)
        for idx in range(n_frames):
            gif.seek(idx)
            loaded_frames.append(gif.convert("RGB"))
    return loaded_frames


if __name__ == "__main__":
    gif_file = export_bouquet_gif("bouquet_3d.gif", colored=True)
    frames_back = load_bouquet_gif(gif_file)
    print(f"Saved and loaded {len(frames_back)} frames from {gif_file} ({frames_back[0].size})")
    # Uncomment to preview in Quick Look on macOS:
    # subprocess.run(["qlmanage", "-p", str(gif_file)], check=False)