import math
import sys
import time

RESET = "\x1b[0m"
PALETTES: dict[str, tuple[int, int, int]] = {
    "tie": (224, 168, 132),
    "stem": (52, 130, 88),
    "leaf": (92, 188, 128),
    # Natural base tones; petal surfaces receive additional inner-to-edge gradients.
    #"rose": (176, 28, 48),
    #"rose_core": (105, 15, 30),
    #"rose_highlight": (255, 112, 126),
    #"rose_shadow": (92, 10, 27),
    #"tulip": (235, 105, 151),
    #"tulip_core": (150, 48, 88),
    #"tulip_highlight": (255, 190, 211),
    #"tulip_shadow": (125, 35, 72),
    "daisy": (226, 224, 211),
    "daisy_core": (242, 173, 35),
    "daisy_highlight": (255, 255, 246),
    "daisy_shadow": (166, 159, 142),
    #"sunflower": (224, 145, 16),
    #"sunflower_core": (73, 39, 22),
    #"sunflower_highlight": (255, 218, 83),
    #"sunflower_shadow": (151, 83, 9),
}


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def normalize(vx: float, vy: float, vz: float) -> tuple[float, float, float]:
    mag = math.hypot(vx, vy, vz)
    if mag < 1e-9:
        return 0.0, 1.0, 0.0
    return vx / mag, vy / mag, vz / mag


def rotate_xyz(
    x: float, y: float, z: float, rx: float, ry: float, rz: float
) -> tuple[float, float, float]:
    cy, sy = math.cos(rx), math.sin(rx)
    y, z = y * cy - z * sy, y * sy + z * cy

    cx, sx = math.cos(ry), math.sin(ry)
    x, z = x * cx + z * sx, -x * sx + z * cx

    cz, sz = math.cos(rz), math.sin(rz)
    x, y = x * cz - y * sz, x * sz + y * cz
    return x, y, z


def shaded_rgb(rgb: tuple[int, int, int], shade: float) -> tuple[int, int, int]:
    factor = lerp(0.45, 1.15, clamp(shade))
    return (
        int(clamp(rgb[0] * factor, 0, 255)),
        int(clamp(rgb[1] * factor, 0, 255)),
        int(clamp(rgb[2] * factor, 0, 255)),
    )


def blend_rgb(
    a: tuple[int, int, int], b: tuple[int, int, int], t: float
) -> tuple[int, int, int]:
    t = clamp(t)
    return tuple(int(lerp(a[i], b[i], t)) for i in range(3))


def ansi_fg(rgb: tuple[int, int, int]) -> str:
    r, g, b = rgb
    return f"\x1b[38;2;{r};{g};{b}m"


def xo_glyph(shade: float, is_core: bool = False, is_stem: bool = False) -> str:
    if is_core:
        return "O" if shade >= 0.42 else "X"
    if is_stem:
        return "O" if shade >= 0.72 else "X"
    return "O" if shade >= 0.54 else "X"


class SceneBuffer:
    def __init__(
        self,
        width: int = 104,
        height: int = 44,
        cam_yaw: float = 0.52,
        cam_pitch: float = -0.28,
        cam_dist: float = 14.8,
        fov: float = 46.0,
        aspect_x: float = 2.0,
    ) -> None:
        self.width = width
        self.height = height
        self.cam_yaw = cam_yaw
        self.cam_pitch = cam_pitch
        self.cam_dist = cam_dist
        self.fov = fov
        self.aspect_x = aspect_x
        self.zbuf = [[-1e9] * width for _ in range(height)]
        self.cbuf = [[" "] * width for _ in range(height)]
        self.rgbbuf: list[list[tuple[int, int, int] | None]] = [
            [None] * width for _ in range(height)
        ]
        self.lx, self.ly, self.lz = normalize(0.45, 0.78, 0.62)

    def plot(
        self,
        x: float,
        y: float,
        z: float,
        nx: float,
        ny: float,
        nz: float,
        rgb: tuple[int, int, int],
        bias: float = 0.0,
        is_core: bool = False,
        is_stem: bool = False,
    ) -> None:
        px, py, pz = rotate_xyz(x, y, z, self.cam_pitch, self.cam_yaw, 0.0)
        rnx, rny, rnz = rotate_xyz(nx, ny, nz, self.cam_pitch, self.cam_yaw, 0.0)

        depth = self.cam_dist - pz
        if depth <= 0.5:
            return

        sx = int(round(self.width * 0.5 + (px * self.fov * self.aspect_x) / depth))
        sy = int(round(self.height * 0.62 - (py * self.fov) / depth))

        if 0 <= sx < self.width and 0 <= sy < self.height and pz > self.zbuf[sy][sx]:
            self.zbuf[sy][sx] = pz
            ndotl = max(0.0, rnx * self.lx + rny * self.ly + rnz * self.lz)
            shade = clamp(0.18 + 0.82 * ndotl + bias)
            self.cbuf[sy][sx] = xo_glyph(shade, is_core=is_core, is_stem=is_stem)
            self.rgbbuf[sy][sx] = shaded_rgb(rgb, shade)

    def to_str(self, use_color: bool = True) -> str:
        lines: list[str] = []
        for y in range(self.height):
            row_chars = self.cbuf[y]
            row_rgbs = self.rgbbuf[y]
            last_non_space = -1
            for x in range(self.width - 1, -1, -1):
                if row_chars[x] != " ":
                    last_non_space = x
                    break
            if last_non_space < 0:
                lines.append("")
                continue
            if not use_color:
                lines.append("".join(row_chars[: last_non_space + 1]))
                continue

            parts: list[str] = []
            prev_code = ""
            for x in range(last_non_space + 1):
                ch = row_chars[x]
                rgb = row_rgbs[x] if ch != " " else None
                code = ansi_fg(rgb) if rgb is not None else ""
                if code != prev_code:
                    if prev_code:
                        parts.append(RESET)
                    if code:
                        parts.append(code)
                    prev_code = code
                parts.append(ch)
            if prev_code:
                parts.append(RESET)
            lines.append("".join(parts))
        return "\n".join(lines)


def _render_stem_tie(scene: SceneBuffer, y_tie: float = -2.2) -> None:
    tie_r = 0.68
    for dy_i in range(-2, 3):
        yy = y_tie + dy_i * 0.07
        for j in range(28):
            a = (2.0 * math.pi * j) / 28.0
            nx, nz = math.cos(a), math.sin(a)
            scene.plot(tie_r * nx, yy, tie_r * nz, nx, 0.0, nz, PALETTES["tie"], is_stem=True)


def _render_leaf_blade(
    scene: SceneBuffer,
    ox: float,
    oy: float,
    oz: float,
    yaw: float,
    pitch: float,
    length: float,
    max_width: float,
    b: float,
) -> None:
    reach = max(0.08, length * lerp(0.15, 1.0, b))
    w_scale = max_width * lerp(0.15, 1.0, b)
    arch = lerp(0.35, -0.35, b)

    for u_i in range(10):
        u = u_i / 9.0
        w_prof = math.sin(u * math.pi) * w_scale
        for v_i in (-3, -2, -1, 0, 1, 2, 3):
            v = v_i / 3.0
            lx = u * reach
            ly = u * arch - (v * v) * 0.08 * reach
            lz = v * w_prof
            wx, wy, wz = rotate_xyz(lx, ly, lz, pitch, yaw, 0.0)
            nx, ny, nz = normalize(-0.2 * math.cos(yaw), 0.92, -0.2 * math.sin(yaw))
            scene.plot(ox + wx, oy + wy, oz + wz, nx, ny, nz, PALETTES["leaf"])


def _render_stem_and_leaf(
    scene: SceneBuffer,
    hx: float,
    hy: float,
    hz: float,
    f_yaw: float,
    scale: float,
    b: float,
    is_top_crown: bool = False,
    stem_base_y: float = -4.2,
) -> None:
    # The stem grows upward during the same bloom cycle as the flower.
    # Its horizontal path never changes, so the bouquet does not sway or rotate.
    growth = lerp(0.12, 1.0, b)
    stem_end_y = lerp(stem_base_y + 0.35, hy - 0.25 * scale, b)
    sr = 0.08 * scale
    for i in range(30):
        t = i / 29.0
        sx = lerp(hx * 0.18, hx, t) + math.sin(t * math.pi) * 0.18 * hx
        sy = lerp(stem_base_y, stem_end_y, t)
        sz = lerp(hz * 0.18, hz, t) + math.cos(t * math.pi) * 0.12 * hz
        # Reveal progressively more of the stem as it grows.
        if t > growth:
            continue
        for j in range(8):
            a = (2.0 * math.pi * j) / 8.0
            nx, nz = math.cos(a), math.sin(a)
            scene.plot(
                sx + sr * nx, sy, sz + sr * nz, nx, 0.0, nz, PALETTES["stem"], is_stem=True
            )

    ly_mid = lerp(stem_base_y, stem_end_y, 0.58)
    lx_mid = lerp(hx * 0.18, hx, 0.58)
    lz_mid = lerp(hz * 0.18, hz, 0.58)
    _render_leaf_blade(
        scene,
        lx_mid,
        ly_mid,
        lz_mid,
        yaw=f_yaw,
        pitch=lerp(-0.4, 0.25, b),
        length=1.05 * scale,
        max_width=0.28 * scale,
        b=b,
    )

    if is_top_crown:
        top_y = lerp(stem_base_y, hy - 0.2 * scale, 0.88)
        top_x = lerp(hx * 0.18, hx, 0.88)
        top_z = lerp(hz * 0.18, hz, 0.88)
        for side_yaw in (f_yaw + 0.75, f_yaw - 0.75):
            _render_leaf_blade(
                scene,
                top_x,
                top_y,
                top_z,
                yaw=side_yaw,
                pitch=lerp(-0.55, 0.35, b),
                length=1.15 * scale,
                max_width=0.30 * scale,
                b=b,
            )


def _render_flower_head(
    scene: SceneBuffer,
    idx: int,
    hx: float,
    hy: float,
    hz: float,
    f_yaw: float,
    f_pitch: float,
    scale: float,
    style: str,
    b: float,
    drop_from_top: float = 0.0,
) -> None:
    """Render a flower head with curved, individually sampled XO petals."""
    petal_rgb = PALETTES[style]
    core_rgb = PALETTES[f"{style}_core"]
    head_y = lerp(-3.85, hy, b)
    cur_y = head_y + drop_from_top * (1.0 - b)

    def emit(
        lx_p: float,
        ly_p: float,
        lz_p: float,
        lnx: float,
        lny: float,
        lnz: float,
        rgb: tuple[int, int, int],
        bias: float = 0.0,
        is_core: bool = False,
    ) -> None:
        # Aim the bloom face toward the fixed camera. Small per-flower offsets
        # keep the arrangement natural instead of making every bloom identical.
        face_pitch = 1.85 + f_pitch * 0.12
        face_yaw = -0.54 + f_yaw * 0.12
        wx, wy, wz = rotate_xyz(
            lx_p * scale, ly_p * scale, lz_p * scale,
            face_pitch, face_yaw, 0.0
        )
        wnx, wny, wnz = rotate_xyz(lnx, lny, lnz, face_pitch, face_yaw, 0.0)
        scene.plot(
            hx + wx, cur_y + wy, hz + wz,
            wnx, wny, wnz, rgb,
            bias=bias, is_core=is_core,
        )

    # Buds stay compact at the start, then expand smoothly with the bloom value.
    opening = b * b * (3.0 - 2.0 * b)
    bud_scale = lerp(0.16, 1.0, opening)

    if style in ("daisy", "sunflower"):
        core_r = lerp(0.20, 0.43 if style == "daisy" else 0.52, opening)
    else:
        core_r = lerp(0.13, 0.31, opening)

    # Rounded, slightly domed flower center.
    core_y_scale = 0.68 if style in ("daisy", "sunflower") else 0.78
    for phi_i in range(9):
        phi = (phi_i / 8.0) * (math.pi * 0.58)
        for th_i in range(20):
            th = (2.0 * math.pi * th_i) / 20.0
            nx = math.sin(phi) * math.cos(th)
            ny = math.cos(phi)
            nz = math.sin(phi) * math.sin(th)
            emit(
                core_r * nx,
                core_r * ny * core_y_scale,
                core_r * nz,
                nx, ny, nz,
                blend_rgb(core_rgb, (255, 205, 105) if style in ("daisy", "sunflower") else (225, 85, 100), clamp(0.18 + 0.42 * ny)),
                is_core=True,
            )

    def draw_petal_ring(
        count: int,
        length: float,
        width: float,
        open_angle: float,
        ring_radius: float = 0.0,
        ring_height: float = 0.0,
        twist: float = 0.0,
        edge_curl: float = 0.0,
        layer_index: int = 0,
    ) -> None:
        """Sample a curved petal surface; more samples produce smoother outlines."""
        for k in range(count):
            az = (2.0 * math.pi * k) / count + idx * 0.23 + twist
            ca, sa = math.cos(az), math.sin(az)

            # More samples make the curved surface read as a continuous petal,
            # while the narrower profile leaves visible valleys between neighbors.
            for u_i in range(21):
                u = u_i / 20.0
                # Rounded base and tip, with a softly tapered shoulder.
                envelope = max(0.0, math.sin(math.pi * (u ** 0.78))) ** 0.78
                half_w = width * 0.78 * envelope * bud_scale

                for v_i in range(-7, 8):
                    v = v_i / 7.0

                    # Closed buds point upward; open petals spread outward.
                    tilt = lerp(0.10, open_angle, opening)
                    radial = (
                        core_r * 0.86
                        + ring_radius
                        + length * math.sin(tilt) * u * bud_scale
                    )
                    lat = v * half_w

                    # A shallow cup and raised centerline give each petal volume.
                    # The outer edges curl slightly upward, leaving a darker groove
                    # between adjacent petals instead of merging into one disk.
                    center_ridge = (1.0 - abs(v)) ** 2 * 0.075 * opening
                    edge_valley = (abs(v) ** 2.4) * edge_curl * (u ** 1.8)
                    cup = (1.0 - v * v) * 0.075 * opening
                    radial += center_ridge - cup

                    px = radial * ca - lat * sa
                    pz = radial * sa + lat * ca
                    py = (
                        ring_height
                        + length * math.cos(tilt) * u * bud_scale
                        - 0.18 * opening * (u ** 1.65)
                        + edge_valley
                        + center_ridge * 0.55
                    )

                    # Normals follow the domed center and curled margins, producing
                    # a highlight down each petal and soft shadow along its edges.
                    nx_local = math.cos(tilt) * ca - v * 0.34 * sa
                    nz_local = math.cos(tilt) * sa + v * 0.34 * ca
                    ny_local = math.sin(tilt) + 0.28 * (1.0 - u) + 0.20 * (1.0 - abs(v))
                    nx, ny, nz = normalize(nx_local, ny_local, nz_local)

                    # Darker near the flower throat, warmer through the middle,
                    # and softly brighter along the outer rim. A little variation
                    # between petals prevents the XO surface from looking flat.
                    shadow_rgb = PALETTES[f"{style}_shadow"]
                    highlight_rgb = PALETTES[f"{style}_highlight"]
                    inner_to_outer = clamp(0.16 + 0.68 * u + 0.10 * abs(v))
                    petal_color = blend_rgb(shadow_rgb, petal_rgb, inner_to_outer)
                    # A slim luminous midrib and softly shaded margins make the
                    # XO glyphs read as separate, folded petals.
                    ridge = clamp(1.0 - abs(v) / 0.42) * 0.16
                    petal_color = blend_rgb(petal_color, highlight_rgb, ridge)
                    rim = clamp((u - 0.70) / 0.30) * (0.20 + 0.18 * abs(v))
                    petal_color = blend_rgb(petal_color, highlight_rgb, rim)
                    margin = clamp((abs(v) - 0.72) / 0.28) * 0.20
                    petal_color = blend_rgb(petal_color, shadow_rgb, margin)
                    shade_bias = (0.025 if k % 2 == 0 else -0.035)
                    shade_bias += 0.012 * layer_index - 0.020 * (1.0 - u)
                    emit(px, py, pz, nx, ny, nz, petal_color, bias=shade_bias)

    if style == "rose":
        # Three staggered rings create the layered, spiral rose appearance.
        # Inner petals remain upright while outer petals open wider.
        draw_petal_ring(
            count=7, length=0.62, width=0.27,
            open_angle=0.72, ring_radius=0.00,
            ring_height=0.08, twist=0.12,
            edge_curl=0.16, layer_index=0,
        )
        draw_petal_ring(
            count=9, length=0.88, width=0.30,
            open_angle=1.02, ring_radius=0.10,
            ring_height=-0.02, twist=0.31,
            edge_curl=0.12, layer_index=1,
        )
        draw_petal_ring(
            count=11, length=1.02, width=0.31,
            open_angle=1.28, ring_radius=0.18,
            ring_height=-0.12, twist=0.16,
            edge_curl=0.10, layer_index=2,
        )

    elif style == "tulip":
        # Six broad petals form a deep cup, with tips gently curving outward.
        draw_petal_ring(
            count=6, length=1.30, width=0.44,
            open_angle=1.03, ring_radius=0.02,
            ring_height=0.02, twist=0.08,
            edge_curl=0.12,
        )

    elif style == "daisy":
        # Sixteen slim, separated petals create a recognizable daisy silhouette.
        draw_petal_ring(
            count=16, length=1.48, width=0.125,
            open_angle=1.43, ring_radius=0.02,
            ring_height=-0.04, twist=0.02,
            edge_curl=0.035,
        )

    elif style == "sunflower":
        # Twenty wider golden petals surround a large dark textured center.
        draw_petal_ring(
            count=20, length=1.55, width=0.17,
            open_angle=1.38, ring_radius=0.04,
            ring_height=-0.05, twist=0.035,
            edge_curl=0.045,
        )


def build_scene(
    blooms: list[float],
    cam_yaw: float = 0.52,
    cam_pitch: float = -0.28,
    width: int = 104,
    height: int = 44,
) -> SceneBuffer:
    scene = SceneBuffer(width=width, height=height, cam_yaw=cam_yaw, cam_pitch=cam_pitch)
    _render_stem_tie(scene)

    # Ten daisies in three tiers (back, middle, front):
    # (x, y, z, yaw, pitch, scale, style, is_top_crown, drop_y)
    flowers = [
        (-3.90, 7.00, -0.80, -0.30, 0.00, 0.72, "daisy", False, 0.0),
        (0.00, 8.00, -0.90, 0.00, 0.00, 0.72, "daisy", False, 0.0),
        (3.90, 7.10, -0.80, 0.30, 0.00, 0.72, "daisy", False, 0.0),
        (-5.80, 4.00, 0.20, -0.45, -0.20, 0.72, "daisy", False, 0.0),
        (-1.95, 4.80, 0.20, -0.15, -0.20, 0.72, "daisy", False, 0.0),
        (1.95, 4.40, 0.20, 0.15, -0.20, 0.72, "daisy", False, 0.0),
        (5.80, 3.90, 0.20, 0.45, -0.20, 0.72, "daisy", False, 0.0),
        (-3.90, 1.20, 1.20, -0.30, -0.20, 0.72, "daisy", False, 0.0),
        (0.00, 1.70, 1.30, 0.00, -0.20, 0.72, "daisy", False, 0.0),
        (3.90, 1.10, 1.20, 0.30, -0.20, 0.72, "daisy", False, 0.0),
    ]

    for idx, (hx, hy, hz, f_yaw, f_pitch, scale, style, is_top_crown, drop_y) in enumerate(flowers):
        b = clamp(blooms[idx] if idx < len(blooms) else 1.0)
        _render_stem_and_leaf(scene, hx, hy, hz, f_yaw, scale, b, is_top_crown=is_top_crown)
        _render_flower_head(
            scene, idx, hx, hy, hz, f_yaw, f_pitch, scale, style, b, drop_from_top=drop_y
        )

    return scene


def render_3d_ascii_bouquet(
    blooms: list[float],
    cam_yaw: float = 0.52,
    cam_pitch: float = -0.28,
    width: int = 104,
    height: int = 44,
    use_color: bool = True,
) -> str:
    return build_scene(blooms, cam_yaw, cam_pitch, width, height).to_str(use_color=use_color)


def animate_bouquet(
    frames: int = 72,
    delay: float = 0.07,
    use_color: bool = True,
    hold_frames: int = 24,
    cam_yaw: float = 0.52,
) -> None:
    """Grow and bloom the complete bouquet simultaneously from a fixed view."""
    num_flowers = 10
    total_steps = frames + hold_frames

    # Fixed camera values are reused unchanged for every frame.
    fixed_cam_yaw = cam_yaw
    fixed_cam_pitch = -0.28

    for i in range(total_steps):
        t = clamp(i / max(1, frames - 1))
        # Smoothstep gives every flower exactly the same growth curve.
        bloom = t * t * (3.0 - 2.0 * t)
        blooms = [bloom] * num_flowers

        frame = render_3d_ascii_bouquet(
            blooms=blooms,
            cam_yaw=fixed_cam_yaw,
            cam_pitch=fixed_cam_pitch,
            width=104,
            height=44,
            use_color=use_color,
        )

        sys.stdout.write("\x1b[2J\x1b[H")
        sys.stdout.write(f"3D ASCII XO Bouquet | Bloom: {bloom * 100:5.1f}%\n")
        sys.stdout.write(frame + "\n")
        sys.stdout.flush()
        time.sleep(delay)


if __name__ == "__main__":
    animate_bouquet()