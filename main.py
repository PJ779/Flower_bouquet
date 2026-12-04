import numpy as np
import matplotlib.pyplot as plt

NX, NY, NZ = 42, 42, 46


def create_voxel_grid(nx: int = NX, ny: int = NY, nz: int = NZ) -> tuple[np.ndarray, np.ndarray]:
    filled = np.zeros((nx, ny, nz), dtype=bool)
    colors = np.empty((nx, ny, nz), dtype=object)
    return filled, colors


def set_voxel(
    filled: np.ndarray,
    colors: np.ndarray,
    x: float,
    y: float,
    z: float,
    hex_color: str,
) -> None:
    xi, yi, zi = int(round(x)), int(round(y)), int(round(z))
    if 0 <= xi < filled.shape[0] and 0 <= yi < filled.shape[1] and 0 <= zi < filled.shape[2]:
        filled[xi, yi, zi] = True
        colors[xi, yi, zi] = hex_color


def map_oriented_coords(
    cx: int, cy: int, cz: int, u: int, v: int, w: int, axis: str = "z", direction: int = 1
) -> tuple[int, int, int]:
    w_signed = direction * w
    if axis == "z":
        return cx + u, cy + v, cz + w_signed
    if axis == "x":
        return cx + w_signed, cy + u, cz + v
    if axis == "y":
        return cx + u, cy + w_signed, cz + v
    raise ValueError("axis must be 'x', 'y', or 'z'")


def fill_ring_or_disk(
    filled: np.ndarray,
    colors: np.ndarray,
    cx: float,
    cy: float,
    z: int,
    r_outer: float,
    hex_color: str,
    r_inner: float = 0.0,
    skip_front: bool = False,
) -> None:
    for x in range(filled.shape[0]):
        for y in range(filled.shape[1]):
            if skip_front and y < cy - 2 and z > 20:
                continue
            dist = np.hypot(x - cx, y - cy)
            if r_inner <= dist <= r_outer:
                set_voxel(filled, colors, x, y, z, hex_color)


def draw_stem(
    filled: np.ndarray,
    colors: np.ndarray,
    p0: np.ndarray,
    p1: np.ndarray,
    stem_color: str = "#2d6a4f",
    leaf_color: str = "#52b788",
) -> None:
    steps = int(np.max(np.abs(p1 - p0))) * 3 + 1
    for t in np.linspace(0.0, 1.0, steps):
        x, y, z = p0 + t * (p1 - p0)
        set_voxel(filled, colors, x, y, z, stem_color)

    mid = (p0 + p1) / 2.0
    set_voxel(filled, colors, mid[0] + 1, mid[1], mid[2], leaf_color)
    set_voxel(filled, colors, mid[0] + 2, mid[1], mid[2] + 1, leaf_color)


def build_vase(filled: np.ndarray, colors: np.ndarray, cx: int, cy: int) -> None:
    profile = [
        (0, 3.4, "#d8cfc0"),
        (1, 4.0, "#f0e8d8"),
        (2, 4.8, "#f0e8d8"),
        (3, 5.4, "#f0e8d8"),
        (4, 5.6, "#c86d51"),
        (5, 5.6, "#f0e8d8"),
        (6, 5.4, "#6b9ac4"),
        (7, 4.8, "#f0e8d8"),
        (8, 4.0, "#f0e8d8"),
        (9, 3.2, "#d62828"),
        (10, 3.5, "#f0e8d8"),
    ]
    for z, radius, col in profile:
        fill_ring_or_disk(filled, colors, cx, cy, z, radius, col)


def build_wrap(filled: np.ndarray, colors: np.ndarray, cx: int, cy: int) -> None:
    for z in range(10, 27):
        r_outer = 3.4 + (z - 10) * 0.56
        col = "#f4acb7" if z % 3 == 0 else "#d4a373"
        fill_ring_or_disk(
            filled,
            colors,
            cx,
            cy,
            z,
            r_outer=r_outer,
            hex_color=col,
            r_inner=max(0.0, r_outer - 1.15),
            skip_front=True,
        )


def build_rose_3d(
    filled: np.ndarray,
    colors: np.ndarray,
    cx: int,
    cy: int,
    cz: int,
    main_col: str = "#d62828",
    dark_col: str = "#9b1b1b",
    axis: str = "z",
    direction: int = 1,
) -> None:
    for w in range(-2, 3):
        r = 2.8 - abs(w) * 0.4
        for u in range(-3, 4):
            for v in range(-3, 4):
                d = np.hypot(u, v)
                if d <= r:
                    col = dark_col if (u + v + w) % 2 == 0 and d > 1.2 else main_col
                    x, y, z = map_oriented_coords(cx, cy, cz, u, v, w, axis, direction)
                    set_voxel(filled, colors, x, y, z, col)


def build_sunflower_3d(
    filled: np.ndarray,
    colors: np.ndarray,
    cx: int,
    cy: int,
    cz: int,
    axis: str = "y",
    direction: int = -1,
) -> None:
    for u in range(-4, 5):
        for v in range(-4, 5):
            r = np.hypot(u, v)
            if r <= 1.7:
                depth_steps = [0, 1] if r <= 1.1 else [0]
                for dw in depth_steps:
                    x, y, z = map_oriented_coords(cx, cy, cz, u, v, dw, axis, direction)
                    set_voxel(filled, colors, x, y, z, "#4a2c18")
            elif r <= 3.9:
                if r > 3.3 and (abs(u) + abs(v)) % 2 == 1:
                    continue
                petal_col = "#ffb703" if (u + v) % 2 == 0 else "#fca311"
                for dw in (-1 if r > 2.8 else 0, 0):
                    x, y, z = map_oriented_coords(cx, cy, cz, u, v, dw, axis, direction)
                    set_voxel(filled, colors, x, y, z, petal_col)

    for u in range(-1, 2):
        for v in range(-1, 2):
            if np.hypot(u, v) <= 1.4:
                x, y, z = map_oriented_coords(cx, cy, cz, u, v, -2, axis, direction)
                set_voxel(filled, colors, x, y, z, "#2d6a4f")


def build_tulip_3d(
    filled: np.ndarray,
    colors: np.ndarray,
    cx: int,
    cy: int,
    cz: int,
    col: str = "#ff758f",
    axis: str = "z",
    direction: int = 1,
) -> None:
    for w in range(-2, 3):
        r = 2.2 if w < 2 else 1.8
        for u in range(-2, 3):
            for v in range(-2, 3):
                dist = np.hypot(u, v)
                if dist <= r and not (w == 2 and dist < 1.1):
                    x, y, z = map_oriented_coords(cx, cy, cz, u, v, w, axis, direction)
                    set_voxel(filled, colors, x, y, z, col)


def build_daisy_3d(
    filled: np.ndarray,
    colors: np.ndarray,
    cx: int,
    cy: int,
    cz: int,
    petal_col: str = "#ffffff",
    axis: str = "y",
    direction: int = -1,
) -> None:
    for u in range(-3, 4):
        for v in range(-3, 4):
            d = np.hypot(u, v)
            if d <= 1.2:
                x, y, z = map_oriented_coords(cx, cy, cz, u, v, 1, axis, direction)
                set_voxel(filled, colors, x, y, z, "#ffd166")
            elif d <= 3.2 and (u == 0 or v == 0 or abs(u) == abs(v)):
                x, y, z = map_oriented_coords(cx, cy, cz, u, v, 0, axis, direction)
                set_voxel(filled, colors, x, y, z, petal_col)


def assemble_bouquet() -> tuple[np.ndarray, np.ndarray]:
    filled, colors = create_voxel_grid(NX, NY, NZ)
    cx, cy = NX // 2, NY // 2

    build_vase(filled, colors, cx, cy)
    build_wrap(filled, colors, cx, cy)

    # (kind, head_xyz, color, axis, direction)
    bouquet = [
        ("rose", np.array([21, 17, 27]), "#d62828", "z", 1),
        ("rose", np.array([15, 21, 32]), "#e63946", "z", 1),
        ("rose", np.array([20, 26, 36]), "#d62828", "z", 1),
        ("sunflower", np.array([27, 16, 30]), None, "x", 1),
        ("sunflower", np.array([13, 15, 27]), None, "y", -1),
        ("tulip", np.array([16, 15, 24]), "#ff758f", "z", 1),
        ("tulip", np.array([27, 25, 34]), "#ff8fa3", "z", 1),
        ("daisy", np.array([18, 17, 29]), "#ffffff", "y", -1),
        ("daisy", np.array([28, 18, 26]), "#ffffff", "x", 1),
        ("daisy", np.array([23, 24, 34]), "#c77dff", "y", -1),
    ]

    base = np.array([cx, cy, 10])
    for kind, pos, col, axis, direction in bouquet:
        draw_stem(filled, colors, base, pos)
        if kind == "rose":
            build_rose_3d(filled, colors, *pos, main_col=col or "#d62828", axis=axis, direction=direction)
        elif kind == "sunflower":
            build_sunflower_3d(filled, colors, *pos, axis=axis, direction=direction)
        elif kind == "tulip":
            build_tulip_3d(filled, colors, *pos, col=col or "#ff758f", axis=axis, direction=direction)
        elif kind == "daisy":
            build_daisy_3d(filled, colors, *pos, petal_col=col or "#ffffff", axis=axis, direction=direction)

    return filled, colors


def render_bouquet(filled: np.ndarray, colors: np.ndarray) -> None:
    fig = plt.figure(figsize=(9, 9))
    ax = fig.add_subplot(111, projection="3d")
    ax.voxels(filled, facecolors=colors, edgecolor="#1f1f1f", linewidth=0.25)

    ax.set_box_aspect([NX, NY, NZ])
    ax.view_init(elev=22, azim=-55)
    ax.set_axis_off()
    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    voxel_filled, voxel_colors = assemble_bouquet()
    render_bouquet(voxel_filled, voxel_colors)