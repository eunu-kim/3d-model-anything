"""Materials for a CAD room: texture files, drawn textures and the shared palette.

A material is one bd_materials.FinishedMaterial. Give the same object to every part that has the same finish.
Repeats are per metre. fit=True is for a picture that covers one face once (label, screen, print).
"""
import base64
import functools
import io
import math
from fractions import Fraction
from pathlib import Path

import numpy as np
from PIL import Image

from .canvas import Canvas, Gradient, css_color  # noqa: F401  (part of this module's interface)

WEB_ASSETS = Path(__file__).resolve().parents[2] / "data" / "web-assets"
DOUBLE = 2  # side=DOUBLE, for an open face that is seen from both sides

# Base colors are the scan's baked colors brightened toward true albedo
COLORS = {
    "wall": "#e6d6ba", "trim": "#eee6d6", "ceiling": "#efe9de", "carpet": "#b6a793", "leather": "#6a4632", "ottoman": "#dccbb4",
    "club_chair": "#b09772", "grey_chair": "#6e655b", "console": "#ece9e2", "mantel": "#e6d5b8", "wood_table": "#a3743f",
}


def mulberry32(seed):
    """Seeded random numbers 0..1, the same sequence as the TypeScript function."""
    m = 0xFFFFFFFF
    s = seed & m

    def rand():
        nonlocal s
        s = (s + 0x6D2B79F5) & m
        t = ((s ^ (s >> 15)) * (1 | s)) & m
        t = ((t + ((t ^ (t >> 7)) * (61 | t))) & m) ^ t
        return (t ^ (t >> 14)) / 4294967296

    return rand


# --- textures ---------------------------------------------------------------------------------

def _pair(v):
    return (v, v) if isinstance(v, (int, float)) else tuple(v)


def _uri(data, mime):
    return f"data:image/{mime};base64," + base64.b64encode(data).decode()


def encode(image, jpeg=None):
    """Data URI of a PIL image or an array 0..255: JPEG for a large opaque picture, else PNG."""
    if not isinstance(image, Image.Image):
        image = Image.fromarray(np.clip(np.asarray(image) + 0.5, 0, 255).astype(np.uint8))
    if image.mode == "RGBA" and image.getextrema()[3][0] == 255:
        image = image.convert("RGB")
    if jpeg is None:
        jpeg = image.width * image.height > 300_000
    buf = io.BytesIO()
    if jpeg and image.mode != "RGBA":
        image.save(buf, "JPEG", quality=92, subsampling=0)
        return _uri(buf.getvalue(), "jpeg")
    image.save(buf, "PNG")
    return _uri(buf.getvalue(), "png")


class Texture:
    """A picture (data URI) with its repeat (x, y) and rotation in degrees."""

    def __init__(self, uri, repeat=1, rotation=0):
        self.uri, self.repeat, self.rotation = uri, _pair(repeat), rotation

    def repeated(self, repeat, rotation=None):
        """The same picture with another repeat."""
        return Texture(self.uri, repeat, self.rotation if rotation is None else rotation)

    def image(self):
        """The picture as a PIL image."""
        return Image.open(io.BytesIO(base64.b64decode(self.uri.split(",", 1)[1])))


@functools.cache
def _file_uri(path):
    return _uri(path.read_bytes(), "png" if path.suffix == ".png" else "jpeg")


def tex(path, repeat=1, rotation=0):
    """Texture file: 'oak_diff.jpg' or 'office-v2/x.jpg' (in textures/), or '/textures/...' as in the web page."""
    p = WEB_ASSETS / path[1:] if path.startswith("/") else WEB_ASSETS / "textures" / path
    if not p.is_file():
        raise FileNotFoundError(f"texture {path}: no file {p}")
    return Texture(_file_uri(p), repeat, rotation)


def image_tex(image, repeat=1, jpeg=None):
    """Texture from a PIL image or an array (rows, columns[, channels]) with values 0..255."""
    return Texture(encode(image, jpeg), repeat)


def canvas_tex(w, h, draw, repeat=1):
    """Texture drawn by draw(c, w, h) on a Canvas."""
    c = Canvas(w, h)
    draw(c, int(w), int(h))
    return Texture(encode(c.image), repeat)


def height_tex(height, strength=1.0, repeat=1, wrap=True):
    """Normal map from a height array (rows from the top); strength is the height of value 1 in pixels."""
    h = np.asarray(height, float) * strength
    if wrap:
        dx, dy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2
    else:
        dy, dx = np.gradient(h)
    n = np.dstack([-dx, dy, np.ones_like(h)])
    return image_tex(n / np.linalg.norm(n, axis=2, keepdims=True) * 127.5 + 127.5, repeat)


def _same_repeat(maps):
    """One repeat per material is all the GLB export has: pictures with other repeats are tiled into a common larger tile."""
    if len({m.repeat for m in maps.values()}) == 1:
        return next(iter(maps.values())).repeat, {k: m.uri for k, m in maps.items()}
    common, counts = [], []
    for axis in (0, 1):
        f = {k: Fraction(m.repeat[axis]).limit_denominator(100) for k, m in maps.items()}
        g = functools.reduce(lambda a, b: Fraction(math.gcd(a.numerator * b.denominator, b.numerator * a.denominator),
                                                   a.denominator * b.denominator), f.values())
        common.append(float(g))
        counts.append({k: int(v / g) for k, v in f.items()})
    if max(n for c in counts for n in c.values()) > 6:  # no small common tile: every map follows the first one
        return next(iter(maps.values())).repeat, {k: m.uri for k, m in maps.items()}
    out = {}
    for k, m in maps.items():
        nx, ny = counts[0][k], counts[1][k]
        if (nx, ny) == (1, 1):
            out[k] = m.uri
            continue
        im = m.image()
        im = im.convert("RGBA" if im.mode in ("RGBA", "P") else "RGB")
        im = im.resize((min(im.width, 2048 // nx), min(im.height, 2048 // ny)), Image.LANCZOS)
        tile = Image.new(im.mode, (im.width * nx, im.height * ny))
        for i in range(nx):
            for j in range(ny):
                tile.paste(im, (i * im.width, j * im.height))
        out[k] = encode(tile)
    return tuple(common), out


# --- materials --------------------------------------------------------------------------------

@functools.cache
def _physics():
    from bd_materials import plastics
    return plastics.abs_().material


def _gray(uri):
    return np.asarray(Texture(uri).image().convert("L"))


def pbr(name, *, color="#ffffff", roughness=1.0, metalness=0.0, map=None, normal_map=None, normal_scale=1.0, roughness_map=None,
        metalness_map=None, emissive=None, emissive_intensity=None, emissive_map=None, ao_map=None, alpha_map=None,
        clearcoat_normal_map=None, transmission_map=None, side=None, fit=False, **values):
    """Material from explicit values and maps: MeshStandardMaterial and MeshPhysicalMaterial in one.

    Maps are Texture objects. normal_scale may be a pair (x, y); a negative y turns the green channel over.
    fit=True: each face shows the picture once (times its repeat). fit=False: repeats are per metre.
    values: opacity, alpha_test, clearcoat, clearcoat_roughness, sheen, sheen_color, sheen_roughness, transmission, ior, thickness,
    attenuation_color, attenuation_distance, specular_intensity, specular_color, anisotropy, iridescence...
    """
    from bd_materials import FinishedMaterial
    from threejs_materials import PbrProperties

    if values.get("clearcoat"):  # a mirror-smooth coat under strong lights overflows half floats: black frames
        values["clearcoat_roughness"] = max(0.05, values.get("clearcoat_roughness") or 0)
    if values.get("sheen") and values.get("sheen_color"):  # GLB holds no strength of the sheen: it goes into its colour
        from PIL import ImageColor
        c = np.array(ImageColor.getrgb(values["sheen_color"])[:3]) / 255
        c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4) * values["sheen"]
        c = np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
        values["sheen"], values["sheen_color"] = 1, "#" + "".join(f"{round(v * 255):02x}" for v in c)
        values.setdefault("sheen_roughness", 1)  # three.js default; GLB reads a missing one as 0: white sparks at the edges
    if emissive_map and emissive is None:
        emissive = "#ffffff"
    sx, sy = _pair(normal_scale)
    maps = {k: m for k, m in dict(
        color_map=map, normal_map=normal_map, roughness=roughness_map, metalness=metalness_map, emissive_map=emissive_map, ao_map=ao_map,
        opacity_map=alpha_map, clearcoat_normal_map=clearcoat_normal_map, transmission_map=transmission_map).items() if m is not None}
    repeat, uris = _same_repeat(maps) if maps else (None, {})
    if "normal_map" in uris and sx * sy < 0:
        n = np.array(Texture(uris["normal_map"]).image().convert("RGB"))
        n[..., 1] = 255 - n[..., 1]
        uris["normal_map"] = encode(n, jpeg=True)
    rough, metal = uris.pop("roughness", None), uris.pop("metalness", None)
    packed = rough  # a gray picture is enough without metal: green is the roughness, blue is multiplied by metalness 0
    if metal or (rough and metalness):
        g, b = _gray(rough) if rough else None, _gray(metal) if metal else None
        if g is not None and b is not None and g.shape != b.shape:
            g = np.asarray(Image.fromarray(g).resize(b.shape[::-1], Image.LANCZOS))
        g, b = np.full_like(b, 255) if g is None else g, np.full_like(g, 255) if b is None else b
        packed = encode(np.dstack([np.zeros_like(g), g, b]), jpeg=True)
    p = PbrProperties.create(name, color=color, roughness=roughness, metalness=metalness, emissive=emissive, emissive_intensity=emissive_intensity,
                             normal_scale=(abs(sx), abs(sx)) if normal_map else None, side=side, **uris, **values)
    if packed:
        p.maps.metallic_roughness = packed  # this slot goes out as it is; the separate slots are packed again as a large PNG
    p.normalize_uvs = fit
    if maps:
        p.texture_repeat, p.texture_rotation = repeat, next(iter(maps.values())).rotation
    return FinishedMaterial(_physics(), pbr=p)


_ADDITIVE = []  # looks of the materials that add light to what is behind them


def additive_names():
    """Names for scene-settings.json `additive`: GLB cannot hold additive blending, so the viewer sets it by material name."""
    return sorted({p.name for p in _ADDITIVE})


def basic(name, color="#ffffff", intensity=1.0, map=None, alpha=None, additive=False, **values):
    """MeshBasicMaterial. There is no unlit mode, so it is black without reflection, and emits the color.
    intensity above 1 is an HDR color (color.multiplyScalar). alpha: texture whose alpha channel makes a soft transparent picture (a glow).
    additive: AdditiveBlending. The room writes additive_names() to scene-settings.json; give each such material a name of its own."""
    if alpha is not None:
        values = {"map": alpha, "opacity": 0.999, "fit": True, **values}  # opacity under 1 selects blending
    m = pbr(name, color="#000000", roughness=1.0, specular_intensity=0.0, emissive=color, emissive_intensity=intensity, emissive_map=map, **values)
    if additive:
        _ADDITIVE.append(m.pbr)
    return m


def textured(color, set, repeat=1, diffuse=True, normal_scale=1, roughness=1, side=None, name=None, **values):
    """Material from the files <set>_diff, _nor, _rough .jpg that exist. color tints the diffuse map."""
    maps = {arg: tex(f"{set}_{slot}.jpg", repeat) for arg, slot in (("map", "diff"), ("normal_map", "nor"), ("roughness_map", "rough"))
            if (slot != "diff" or diffuse) and (WEB_ASSETS / "textures" / f"{set}_{slot}.jpg").is_file()}
    if not maps:
        raise FileNotFoundError(f"texture set {set}")
    return pbr(name or f"{Path(set).name}-{color.lstrip('#')}", color=color, normal_scale=normal_scale, roughness=roughness, side=side, **maps, **values)


def tint(material, name, repeat=None, **changes):
    """Copy of a material with a new name and changed values (color, roughness, opacity...) or texture repeat; the maps stay."""
    from bd_materials import FinishedMaterial
    p = material.pbr.override(**changes)
    if repeat is not None:
        p.texture_repeat = _pair(repeat)
    p.name = p.id = name
    return FinishedMaterial(material.material, pbr=p)


class LazyPalette:
    """Named materials, each made on first use: drawing every texture of a palette for one part is slow."""

    def __init__(self, makers):
        self._makers = makers

    def __getattr__(self, name):
        if name.startswith("_") or name not in self._makers:
            raise AttributeError(f"no material {name!r} in the palette: {', '.join(self.__dict__.get('_makers', ()))}")
        value = self._makers[name]()
        value.pbr.name = value.pbr.id = name
        setattr(self, name, value)
        return value

    def names(self):
        return list(self._makers)


# --- drawn patterns ---------------------------------------------------------------------------

def plaid_texture(repeat=1):
    """The ottoman's beige/pink/grey tartan. One tile is about 0.3 m."""
    def draw(c, s, _):
        c.fill_style = "#e3d3c1"
        c.fill_rect(0, 0, s, s)
        for off, w, color, a in (  # offset, width (fraction of tile), color, alpha
                (0.0, 0.16, "#c9a99a", 0.55),  # dusty pink wide band
                (0.2, 0.025, "#6f6a5c", 0.8),  # dark olive pinstripes
                (0.25, 0.025, "#6f6a5c", 0.8),
                (0.42, 0.1, "#b9ab93", 0.55),  # taupe band
                (0.6, 0.012, "#8a4f4a", 0.7),  # red hairline
                (0.72, 0.05, "#8d8575", 0.6),  # grey band
                (0.86, 0.018, "#6f6a5c", 0.8)):
            c.global_alpha = a
            c.fill_style = color
            c.fill_rect(off * s, 0, w * s, s)  # warp
            c.fill_rect(0, off * s, s, w * s)  # weft
        c.global_alpha = 0.06  # woven texture: fine diagonal twill lines
        c.stroke_style = "#000"
        for i in range(-s, s, 4):
            c.begin_path()
            c.move_to(i, 0)
            c.line_to(i + s, s)
            c.stroke()
    return canvas_tex(512, 512, draw, repeat)


def stripe_texture(repeat=1):
    """Grey armchair's woven stripes (vertical)."""
    def draw(c, s, _):
        c.fill_style = "#726a60"
        c.fill_rect(0, 0, s, s)
        for off, w, color in ((0.05, 0.06, "#4e4841"), (0.3, 0.02, "#8f877b"), (0.36, 0.02, "#8f877b"), (0.6, 0.08, "#57514a"), (0.85, 0.03, "#8f877b")):
            c.fill_style = color
            c.fill_rect(off * s, 0, w * s, s)
    return canvas_tex(256, 256, draw, repeat)


def painting_texture(repeat=1):
    """Abstract blue/gold painting above the sofa"""
    def draw(c, s, _):
        g = c.create_linear_gradient(0, 0, s, s)
        for at, color in ((0, "#3d5c8c"), (0.5, "#6d8fb8"), (1, "#2c4468")):
            g.add_color_stop(at, color)
        c.fill_style = g
        c.fill_rect(0, 0, s, s)
        rand = mulberry32(7)
        palette = ["#d9b45a", "#e8e1cf", "#1f3050", "#8fb0d6", "#b98a3e", "#f2efe6"]
        for _i in range(900):
            c.global_alpha = 0.25 + rand() * 0.5
            c.fill_style = palette[int(rand() * len(palette))]
            x, y = rand() * s, rand() * s
            c.begin_path()
            c.ellipse(x, y, 2 + rand() * 14, 1 + rand() * 5, rand() * math.pi)
            c.fill()
    return canvas_tex(512, 512, draw, repeat)


def kilim_texture(repeat=1):
    """Rug-like patterned floor cushion near the fireplace"""
    def draw(c, s, _):
        c.fill_style = "#3a4150"
        c.fill_rect(0, 0, s, s)
        rand = mulberry32(3)
        palette = ["#b07a4f", "#d8c7a8", "#6b2f2c", "#7c8aa0"]
        for y in range(0, s, 16):
            for x in range(8 if (y // 16) % 2 else 0, s, 16):
                c.fill_style = palette[int(rand() * len(palette))]
                c.begin_path()
                c.move_to(x + 8, y)
                for p in ((x + 16, y + 8), (x + 8, y + 16), (x, y + 8)):
                    c.line_to(*p)
                c.fill()
    return canvas_tex(256, 256, draw, repeat)


# --- shared material palette ------------------------------------------------------------------

def plaster(color, name="plaster"):
    return pbr(name, color=color, roughness=0.92, normal_map=tex("plaster_nor.jpg", 0.5), normal_scale=0.15)


@functools.cache
def materials():
    """Generic palette: materials().brass, .oak, .wood_floor ... (see .names())."""
    C = COLORS
    plain = lambda color, roughness=1.0, metalness=0.0, **kw: lambda: pbr("plain", color=color, roughness=roughness, metalness=metalness, **kw)
    return LazyPalette({
        "wall": lambda: plaster(C["wall"]),
        "ceiling": lambda: plaster(C["ceiling"]),
        "trim": plain(C["trim"], 0.55, side=DOUBLE),
        "carpet": lambda: textured(C["carpet"], "carpet", 1.2, normal_scale=1.2),
        "wood_floor": lambda: textured("#ffffff", "woodfloor", 0.5, roughness=0.8),
        "leather": lambda: textured(C["leather"], "leather", 1.5, roughness=1, normal_scale=0.8),
        "club_chair": lambda: textured(C["club_chair"], "linen", 3, normal_scale=1.5),
        "linen_white": lambda: textured("#f1ece2", "linen", 3),
        "grey_chair": lambda: pbr("grey", map=stripe_texture((5, 1)), normal_map=tex("wool_nor.jpg", 3), roughness=1),
        "ottoman": lambda: pbr("ottoman", map=plaid_texture(3.3), normal_map=tex("linen_nor.jpg", 3), roughness=0.95),
        "oak": lambda: textured("#c89a68", "oak", 1.5, roughness=0.7),
        "dark_wood": lambda: textured("#6b4a32", "oak", 1.5, roughness=0.6),
        "console": plain(C["console"], 0.5),
        "mantel": plain(C["mantel"], 0.75),
        "brass": plain("#c9a45c", 0.3, 1),
        "silver": plain("#b8b8b8", 0.35, 1),
        "iron": plain("#2b2b2b", 0.5, 0.6),
        "gilt": plain("#b08a45", 0.35, 0.9),
        "black_gloss": plain("#050505", 0.12, 0.2),
        "black_matte": plain("#111111", 0.8),
        "soot": plain("#141210", 1),
        "glass": plain("#0b1016", 0.05, 0.3, opacity=0.85),
        "mirror": plain("#c9b893", 0.06, 1),
        "candle": plain("#f4efe4", 0.6, emissive="#ffcf8a", emissive_intensity=0.05),
        "lamp_shade": plain("#f5efe2", 0.9, emissive="#ffd59a", emissive_intensity=0.9, side=DOUBLE),
        "bulb_glow": lambda: basic("bulb", "#fff4dc"),
        "pot_light_trim": plain("#f4f2ee", 0.4),
        "painting": lambda: pbr("painting", map=painting_texture(), roughness=0.8, fit=True),
        "kilim": lambda: pbr("kilim", map=kilim_texture(), roughness=1, fit=True),
    })
