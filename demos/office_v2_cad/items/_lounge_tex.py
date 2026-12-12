"""Drawn pictures for the lounge corner. Each returns a Texture: the map of a material."""
import math

from packages.room_runtime_cad.materials import canvas_tex, mulberry32


def ply_edge_texture():
    """Molded plywood edge: thin alternating birch and dark glue lines across v."""
    def draw(c, w, h):
        rnd, layers = mulberry32(11), 7
        for k in range(layers):
            y0, y1 = k / layers * h, (k + 1) / layers * h
            c.fill_style = "#5a2c18" if k in (0, layers - 1) else "#d8b98f" if k % 2 else "#c9a57a"
            c.fill_rect(0, y0, w, y1 - y0)
            c.fill_style = "rgba(60,35,20,0.55)"
            c.fill_rect(0, y1 - 1, w, 1.2)
        for _ in range(900):
            c.fill_style = f"rgba({'90,55,30' if rnd() > 0.5 else '240,220,190'},{rnd() * 0.12})"
            c.fill_rect(rnd() * w, rnd() * h, 6 + rnd() * 30, 1)
    return canvas_tex(512, 64, draw)


def rib_stripe_texture(stripes, base):
    """Knit rib with stripes across v (collar, cuffs, waistband). stripes: [(v0, v1, color)]."""
    def draw(c, w, h):
        c.fill_style = base
        c.fill_rect(0, 0, w, h)
        for v0, v1, col in stripes:
            c.fill_style = col
            c.fill_rect(0, h - v1 * h, w, (v1 - v0) * h)
        for x in range(0, w, 8):
            c.fill_style = "rgba(0,0,0,0.22)"
            c.fill_rect(x, 0, 2, h)
            c.fill_style = "rgba(255,255,255,0.06)"
            c.fill_rect(x + 4, 0, 2, h)
    return canvas_tex(128, 256, draw)


def _disc(c, x, y, r, color):
    c.fill_style = color
    c.begin_path()
    c.arc(x, y, r, 0, math.pi * 2)
    c.fill()


def chrome_pillow_texture():
    """Pillow face: white plush with an oversized, off-center Chrome logo."""
    def draw(c, s, _):
        rnd = mulberry32(5)
        c.fill_style = "#f4f3ef"
        c.fill_rect(0, 0, s, s)
        cx, cy, R = s * 0.63, s * 0.66, s * 0.5
        ri = R * 0.46
        c.save()
        c.begin_path()
        c.arc(cx, cy, R, 0, math.pi * 2)
        c.clip()
        for k, col in enumerate(("#e8453c", "#f9bb2d", "#3aa757")):  # each sector's edge is sheared a little for the swirl
            a0 = math.pi * 0.95 + k * math.pi * 2 / 3
            a1 = a0 + math.pi * 2 / 3
            c.fill_style = col
            c.begin_path()
            c.move_to(cx + math.cos(a0 + 0.9) * ri, cy + math.sin(a0 + 0.9) * ri)
            c.line_to(cx + math.cos(a0) * R * 1.05, cy + math.sin(a0) * R * 1.05)
            c.arc(cx, cy, R * 1.05, a0, a1)
            c.line_to(cx + math.cos(a1 + 0.9) * ri, cy + math.sin(a1 + 0.9) * ri)
            c.close_path()
            c.fill()
        c.restore()
        _disc(c, cx, cy, ri, "#ffffff")
        _disc(c, cx, cy, ri * 0.8, "#4a8ff0")
        for _i in range(6000):
            c.fill_style = "rgba(255,255,255,0.06)" if rnd() > 0.5 else "rgba(0,0,0,0.035)"
            c.fill_rect(rnd() * s, rnd() * s, 2, 2)
    return canvas_tex(512, 512, draw)


def cap_logo_texture():
    """Black cap front panel: orange three-block logo."""
    def draw(c, s, _):
        c.fill_style = "#141416"
        c.fill_rect(0, 0, s, s)
        q, cx, cy = s * 0.1, s / 2, s * 0.52
        c.fill_style = "#e8572a"
        c.fill_rect(cx - q / 2 + q * 0.2, cy - q * 1.1, q, q)
        c.fill_rect(cx - q * 1.05, cy, q, q)
        c.fill_rect(cx + q * 0.05 + q * 0.2, cy, q, q)
    return canvas_tex(256, 256, draw)


def cap_patch_texture():
    """Round side patch (green, white, red)."""
    def draw(c, s, _):
        c.fill_style = "#141416"
        c.fill_rect(0, 0, s, s)
        c.save()
        c.begin_path()
        c.arc(s / 2, s / 2, s * 0.44, 0, math.pi * 2)
        c.clip()
        for k, col in enumerate(("#2f8f4e", "#f1efe8", "#d23b33")):
            c.fill_style = col
            c.fill_rect(s * k / 3, 0, s / 3, s)
        c.restore()
        c.stroke_style, c.line_width = "#d9d6cc", 5
        c.begin_path()
        c.arc(s / 2, s / 2, s * 0.44, 0, math.pi * 2)
        c.stroke()
    return canvas_tex(128, 128, draw)


def roomba_top_texture():
    """Roomba 650 top: charcoal speckled plastic, faceplate, ring and buttons (the picture is the disc)."""
    def draw(c, s, _):
        rnd, cx = mulberry32(21), s / 2
        c.fill_style = "#18191b"
        c.fill_rect(0, 0, s, s)
        for _i in range(16000):
            c.fill_style = "rgba(255,255,255,0.05)" if rnd() > 0.5 else "rgba(0,0,0,0.08)"
            c.fill_rect(rnd() * s, rnd() * s, 1.5, 1.5)
        _disc(c, cx, cx, s * 0.235, "#121214")
        c.stroke_style, c.line_width = "#d9c23c", s * 0.012
        c.begin_path()
        c.arc(cx, cx, s * 0.205, 0, math.pi * 2)
        c.stroke()
        _disc(c, cx, cx, s * 0.085, "#6d6f73")
        _disc(c, cx, cx, s * 0.065, "#2a2b2e")
        c.fill_style, c.font, c.text_align, c.text_baseline = "#9fa2a6", f"bold {s * 0.028}px sans-serif", "center", "middle"
        c.fill_text("CLEAN", cx, cx)
        for dx in (-0.06, 0, 0.06):
            _disc(c, cx + dx * s, cx + s * 0.14, s * 0.014, "#3a3b3f")
        c.fill_style = "#0d0d0e"  # handle slot toward the back
        c.begin_path()
        c.ellipse(cx, cx - s * 0.31, s * 0.1, s * 0.022, 0, 0, math.pi * 2)
        c.fill()
        c.stroke_style, c.line_width = "rgba(0,0,0,0.6)", 3  # bumper seam across the front
        c.begin_path()
        c.arc(cx, cx, s * 0.47, math.pi * 0.06, math.pi * 0.94)
        c.stroke()
    return canvas_tex(512, 512, draw)


def box_label_texture():
    """Cardboard box label."""
    def draw(c, w, h):
        rnd = mulberry32(4)
        c.fill_style = "#a77b4f"
        c.fill_rect(0, 0, w, h)
        for _ in range(1500):
            c.fill_style = f"rgba({'80,50,25' if rnd() > 0.5 else '210,170,120'},{rnd() * 0.12})"
            c.fill_rect(rnd() * w, rnd() * h, 1 + rnd() * 4, 1)
        c.fill_style = "#f4f2ec"
        c.fill_rect(w * 0.55, h * 0.36, w * 0.24, h * 0.2)
        c.fill_style = "#333"
        for k in range(3):
            c.fill_rect(w * 0.57, h * (0.4 + k * 0.045), w * (0.12 + (k % 2) * 0.06), 2)
    return canvas_tex(256, 128, draw)
