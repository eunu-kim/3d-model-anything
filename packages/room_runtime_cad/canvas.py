"""The part of the browser's 2D canvas that room textures use, in snake_case, on a Pillow image."""
import functools
import math
import re
from types import SimpleNamespace

import numpy as np
from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter, ImageFont

_SS = 4  # supersampling of drawn shapes
_FONTS = {  # family -> file stem; the fonts a browser of the same Linux machine takes for the family
    "arial": "liberation/LiberationSans", "helvetica": "liberation/LiberationSans", "liberation sans": "liberation/LiberationSans",
    "courier new": "liberation/LiberationMono", "courier": "liberation/LiberationMono", "times new roman": "liberation/LiberationSerif",
    "monospace": "dejavu/DejaVuSansMono", "georgia": "noto/NotoSerif", "serif": "noto/NotoSerif", "sans-serif": "noto/NotoSans",
    "system-ui": "noto/NotoSans",
}


def css_color(c):
    """(r, g, b, a) 0..255 of '#rgb', '#rrggbb[aa]', 'rgb()', 'rgba()', 'hsl()' or a color name."""
    m = re.fullmatch(r"rgba?\(([^)]*)\)", c.strip())
    if m:
        v = [float(x) for x in re.split(r"[\s,/]+", m.group(1).strip())]
        return (*(int(min(255, max(0, x)) + 0.5) for x in v[:3]), (v[3] if len(v) > 3 else 1.0) * 255)
    rgba = ImageColor.getcolor(c, "RGBA")
    return (*rgba[:3], float(rgba[3]))


@functools.lru_cache(512)
def _font(css, scale=1.0):
    m = re.fullmatch(r"(.*?)([\d.]+)px\s+(.+)", css.strip())
    if not m:
        raise ValueError(f"font {css!r}: expected '[italic] [bold|700] 30px Family, ...'")
    style, size, families = m.group(1).lower(), float(m.group(2)) * scale, [f.strip(" '\"").lower() for f in m.group(3).split(",")]
    weight = re.search(r"\d+", style)
    bold, italic = "bold" in style or bool(weight and int(weight.group()) >= 600), "italic" in style
    stem = next((_FONTS[f] for f in families if f in _FONTS), "noto/NotoSans")
    kind = ("Bold" if bold else "") + ("Italic" if italic else "") or "Regular"
    if "DejaVu" in stem:
        kind = kind.replace("Italic", "Oblique").replace("Regular", "")
    root = "/usr/share/fonts/truetype/"
    for path in (root + stem + (f"-{kind}" if kind else "") + ".ttf", root + f"liberation/LiberationSans-{'Bold' if bold else 'Regular'}.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    raise OSError(f"no font file for {css!r} under {root}")


class Gradient:
    def __init__(self, kind, args):
        self.kind, self.args, self.stops = kind, args, []

    def add_color_stop(self, offset, color):
        self.stops.append((offset, css_color(color)))

    def at(self, x, y):
        if self.kind == "linear":
            x0, y0, x1, y1 = self.args
            t = ((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / ((x1 - x0) ** 2 + (y1 - y0) ** 2)
        else:  # the larger root t of |p - c(t)| = r(t)
            x0, y0, r0, x1, y1, r1 = self.args
            dx, dy, dr = x1 - x0, y1 - y0, r1 - r0
            a = dx * dx + dy * dy - dr * dr
            b, c = (x - x0) * dx + (y - y0) * dy + r0 * dr, (x - x0) ** 2 + (y - y0) ** 2 - r0 * r0
            if abs(a) < 1e-9:
                t = c / (2 * b)
            else:
                root = np.sqrt(np.maximum(b * b - a * c, 0))
                t = np.maximum((b + root) / a, (b - root) / a)
        stops = sorted(self.stops, key=lambda s: s[0])
        offsets = [s[0] for s in stops]
        return np.dstack([np.interp(t, offsets, [s[1][i] for s in stops]) for i in range(4)])


class Canvas:
    """State: fill_style, stroke_style (color or gradient), line_width, line_cap ('butt', 'round', 'square'), global_alpha, font,
    text_align, text_baseline, shadow_color, shadow_blur, shadow_offset_x, shadow_offset_y, filter_blur (pixels; CSS filter blur(npx)),
    global_composite_operation ('source-over', 'destination-in', 'destination-out', 'lighter', 'multiply').
    Corners of a stroked path are round. The picture is in .image (RGBA).
    """
    _DEFAULT = dict(fill_style="#000000", stroke_style="#000000", line_width=1.0, line_cap="butt", line_join="miter", global_alpha=1.0,
                    font="10px sans-serif", text_align="left", text_baseline="alphabetic", shadow_color="rgba(0,0,0,0)", shadow_blur=0,
                    shadow_offset_x=0, shadow_offset_y=0, filter_blur=0, global_composite_operation="source-over",
                    _m=(1, 0, 0, 1, 0, 0), _clip=None)

    def __init__(self, w, h):
        self.image = Image.new("RGBA", (int(w), int(h)), (0, 0, 0, 0))
        self.__dict__.update(self._DEFAULT)
        self._stack, self._path = [], []

    # state and transform
    def save(self):
        self._stack.append({k: self.__dict__[k] for k in self._DEFAULT})

    def restore(self):
        if self._stack:
            self.__dict__.update(self._stack.pop())

    def transform(self, a, b, c, d, e, f):
        A, B, C, D, E, F = self._m
        self._m = (A * a + C * b, B * a + D * b, A * c + C * d, B * c + D * d, A * e + C * f + E, B * e + D * f + F)

    def translate(self, x, y):
        self.transform(1, 0, 0, 1, x, y)

    def rotate(self, angle):
        self.transform(math.cos(angle), math.sin(angle), -math.sin(angle), math.cos(angle), 0, 0)

    def scale(self, x, y=None):
        self.transform(x, 0, 0, x if y is None else y, 0, 0)

    def set_transform(self, a=1, b=0, c=0, d=1, e=0, f=0):
        self._m = (a, b, c, d, e, f)

    def _pt(self, x, y):
        a, b, c, d, e, f = self._m
        return (a * x + c * y + e, b * x + d * y + f)

    def _local(self, p):
        a, b, c, d, e, f = self._m
        k, x, y = a * d - b * c, p[0] - e, p[1] - f
        return ((d * x - c * y) / k, (a * y - b * x) / k)

    # path: list of [points in pixels, closed]
    def begin_path(self):
        self._path = []

    def move_to(self, x, y):
        self._path.append([[self._pt(x, y)], False])

    def _open(self, first):
        """Points of the open subpath; after close_path a new one starts where the last one started."""
        if not self._path:
            self._path.append([[first], False])
        elif self._path[-1][1]:
            self._path.append([[self._path[-1][0][0]], False])
        return self._path[-1][0]

    def line_to(self, x, y):
        p = self._pt(x, y)
        self._open(p).append(p)

    def _curve(self, *ctrl):
        ctrl = [self._pt(*p) for p in ctrl]
        points = self._open(ctrl[0])
        P = np.array([points[-1], *ctrl])
        t = np.linspace(0, 1, min(64, 4 + int(np.abs(np.diff(P, axis=0)).sum() / 4)) + 1)[1:, None]
        k = len(ctrl)
        points.extend(map(tuple, sum(math.comb(k, i) * (1 - t) ** (k - i) * t ** i * P[i] for i in range(k + 1))))

    def quadratic_curve_to(self, cx, cy, x, y):
        self._curve((cx, cy), (x, y))

    def bezier_curve_to(self, ax, ay, bx, by, x, y):
        self._curve((ax, ay), (bx, by), (x, y))

    def ellipse(self, x, y, rx, ry, rotation=0, start=0, end=2 * math.pi, anticlockwise=False):
        full = 2 * math.pi
        sweep = end - start
        if anticlockwise:
            sweep = -full if sweep <= -full else -((start - end) % full)
        else:
            sweep = full if sweep >= full else sweep % full
        a, b, c, d, e, f = self._m
        big = max(abs(rx), abs(ry)) * max(math.hypot(a, b), math.hypot(c, d))
        t = start + np.linspace(0, sweep, 2 + int(min(180, 10 + 6 * math.sqrt(big)) * abs(sweep) / full) + 1)
        u, v, cr, sr = np.cos(t) * rx, np.sin(t) * ry, math.cos(rotation), math.sin(rotation)
        X, Y = x + u * cr - v * sr, y + u * sr + v * cr
        points = list(zip((a * X + c * Y + e).tolist(), (b * X + d * Y + f).tolist()))
        self._open(points[0]).extend(points)

    def arc(self, x, y, r, start=0, end=2 * math.pi, anticlockwise=False):
        self.ellipse(x, y, r, r, 0, start, end, anticlockwise)

    def rect(self, x, y, w, h):
        self._path.append([[self._pt(x, y), self._pt(x + w, y), self._pt(x + w, y + h), self._pt(x, y + h)], True])

    def round_rect(self, x, y, w, h, r=0):
        r = [min(v, abs(w) / 2, abs(h) / 2) for v in ([r] * 4 if isinstance(r, (int, float)) else (list(r) * 4)[:4])]
        self.move_to(x + r[0], y)
        for cx, cy, q, a in ((x + w - r[1], y + r[1], r[1], -0.5), (x + w - r[2], y + h - r[2], r[2], 0),
                             (x + r[3], y + h - r[3], r[3], 0.5), (x + r[0], y + r[0], r[0], 1)):
            self.arc(cx, cy, q, a * math.pi, (a + 0.5) * math.pi)
        self.close_path()

    def close_path(self):
        if self._path:
            self._path[-1][1] = True

    # painting: every operation makes a coverage mask on its bounding box
    def _box(self, points, pad):
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        x0, y0 = max(0, math.floor(min(xs)) - pad), max(0, math.floor(min(ys)) - pad)
        x1, y1 = min(self.image.width, math.ceil(max(xs)) + pad), min(self.image.height, math.ceil(max(ys)) + pad)
        return (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None

    def _pad(self):
        shift = max(abs(self.shadow_offset_x), abs(self.shadow_offset_y)) if css_color(self.shadow_color)[3] else 0
        blur = self.shadow_blur * 1.5 if css_color(self.shadow_color)[3] else 0
        return 1 + math.ceil(max(blur + shift, 0) + 3 * self.filter_blur)

    def _fill_mask(self, path, evenodd=False):
        path = [p for p, _ in path if len(p) > 2]
        box = self._box([p for s in path for p in s], self._pad()) if path else None
        if not box:
            return None, None
        masks = []
        for s in path:
            m = Image.new("L", ((box[2] - box[0]) * _SS, (box[3] - box[1]) * _SS))
            ImageDraw.Draw(m).polygon([((x - box[0]) * _SS - 0.5, (y - box[1]) * _SS - 0.5) for x, y in s], fill=255)
            masks.append(m)
        if len(masks) == 1:
            return box, masks[0].reduce(_SS)
        if evenodd:
            return box, functools.reduce(ImageChops.difference, masks).reduce(_SS)
        area = lambda s: sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(s, s[1:] + s[:1]))
        wind = sum((1 if area(s) > 0 else -1) * (np.asarray(m, np.int16) // 255) for s, m in zip(path, masks))
        return box, Image.fromarray(((wind != 0) * 255).astype(np.uint8)).reduce(_SS)

    def _stroke_mask(self, path):
        w = self.line_width * math.sqrt(abs(self._m[0] * self._m[3] - self._m[1] * self._m[2]))
        path = [p + p[:2] if closed else p for p, closed in path if len(p) > 1]
        box = self._box([p for s in path for p in s], self._pad() + math.ceil(w)) if path and w > 0 else None
        if not box:
            return None, None
        ss = _SS if w >= 1 else 8
        m = Image.new("L", ((box[2] - box[0]) * ss, (box[3] - box[1]) * ss))
        d, r = ImageDraw.Draw(m), w * ss / 2
        for s in path:
            q = [((x - box[0]) * ss - 0.5, (y - box[1]) * ss - 0.5) for x, y in s]
            if self.line_cap == "square":
                for i, j in ((0, 1), (-1, -2)):
                    k = math.dist(q[i], q[j]) or 1
                    q[i] = tuple(a + (a - b) / k * r for a, b in zip(q[i], q[j]))
            d.line(q, fill=255, width=max(1, round(2 * r)), joint="curve")
            if self.line_cap == "round":
                for x, y in (q[0], q[-1]):
                    d.ellipse((x - r, y - r, x + r, y + r), fill=255)
        return box, m.reduce(ss)

    def _paint(self, box, mask, style):
        if box is None:
            return
        if self.filter_blur:
            mask = mask.filter(ImageFilter.GaussianBlur(self.filter_blur))
        if css_color(self.shadow_color)[3] and (self.shadow_blur or self.shadow_offset_x or self.shadow_offset_y):
            soft = ImageChops.offset(mask, round(self.shadow_offset_x), round(self.shadow_offset_y))
            self._blend(box, soft.filter(ImageFilter.GaussianBlur(self.shadow_blur / 2)), self.shadow_color)
        self._blend(box, mask, style)

    def _blend(self, box, mask, style):
        if self._clip is not None:
            mask = ImageChops.multiply(mask, self._clip.crop(box))
        if isinstance(style, Gradient):
            y, x = np.mgrid[box[1]:box[3], box[0]:box[2]] + 0.5
            rgba = style.at(*self._local((x, y)))
            rgba[..., 3] *= self.global_alpha * np.asarray(mask, float) / 255
            src = Image.fromarray((rgba + 0.5).astype(np.uint8), "RGBA")
        else:
            c = css_color(style)
            k = c[3] / 255 * self.global_alpha
            src = Image.new("RGBA", mask.size, (*c[:3], 0))
            src.putalpha(mask if k >= 1 else mask.point([int(i * k + 0.5) for i in range(256)]))
        self._composite(box, src)

    def _composite(self, box, src):
        op = self.global_composite_operation
        if op == "source-over":
            self.image.alpha_composite(src, box[:2])
        elif op in ("destination-in", "destination-out"):  # destination-in clears everything outside the shape
            a = Image.new("L", self.image.size)
            a.paste(src.getchannel("A"), box)
            self.image.putalpha(ImageChops.multiply(self.image.getchannel("A"), ImageChops.invert(a) if op == "destination-out" else a))
        elif op in ("lighter", "multiply"):
            dst, s = np.asarray(self.image.crop(box), float), np.asarray(src, float)
            a = s[..., 3:] / 255
            rgb = dst[..., :3] + s[..., :3] * a if op == "lighter" else dst[..., :3] * (1 - a + a * s[..., :3] / 255)
            out = np.dstack([rgb, np.maximum(dst[..., 3:], s[..., 3:])])
            self.image.paste(Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8), "RGBA"), box)
        else:
            raise NotImplementedError(f"composite operation {op}")

    def fill(self, rule="nonzero"):
        self._paint(*self._fill_mask(self._path, rule == "evenodd"), self.fill_style)

    def stroke(self):
        self._paint(*self._stroke_mask(self._path), self.stroke_style)

    def clip(self, rule="nonzero"):
        box, mask = self._fill_mask(self._path, rule == "evenodd")
        full = Image.new("L", self.image.size)
        if box:
            full.paste(mask, box)
        self._clip = full if self._clip is None else ImageChops.multiply(full, self._clip)

    def _corners(self, x, y, w, h):
        return [self._pt(x, y), self._pt(x + w, y), self._pt(x + w, y + h), self._pt(x, y + h)]

    def fill_rect(self, x, y, w, h):
        p = self._corners(x, y, w, h)
        if self._m[1] or self._m[2]:
            return self._paint(*self._fill_mask([[p, True]]), self.fill_style)
        (x0, x1), (y0, y1) = sorted((p[0][0], p[2][0])), sorted((p[0][1], p[2][1]))  # level rectangle: exact coverage
        box = self._box(p, self._pad() - 1)
        if not box or x0 == x1 or y0 == y1:
            return
        cover = lambda a, b, lo, hi: np.clip(np.minimum(np.arange(lo, hi) + 1, b) - np.maximum(np.arange(lo, hi), a), 0, 1)
        mask = np.outer(cover(y0, y1, box[1], box[3]), cover(x0, x1, box[0], box[2]))
        self._paint(box, Image.fromarray((mask * 255 + 0.5).astype(np.uint8)), self.fill_style)

    def stroke_rect(self, x, y, w, h):
        k = self.line_width / 2
        path = [[self._corners(x - k, y - k, w + 2 * k, h + 2 * k), True]]
        if w > 2 * k and h > 2 * k:
            path.append([self._corners(x + k, y + k, w - 2 * k, h - 2 * k), True])
        self._paint(*self._fill_mask(path, True), self.stroke_style)

    def clear_rect(self, x, y, w, h):
        p = self._corners(x, y, w, h)
        self.image.paste((0, 0, 0, 0), tuple(round(v) for v in (*p[0], *p[2])))

    def create_linear_gradient(self, x0, y0, x1, y1):
        return Gradient("linear", (x0, y0, x1, y1))

    def create_radial_gradient(self, x0, y0, r0, x1, y1, r1):
        return Gradient("radial", (x0, y0, r0, x1, y1, r1))

    # text
    def measure_text(self, text):
        """Object with .width, as in the browser."""
        return SimpleNamespace(width=_font(self.font, 8).getlength(str(text)) / 8)

    def _place(self, picture, corner):
        """Resample a picture whose pixel (u, v) lies at corner(u, v) of the canvas: (box, picture on the box)."""
        o, u, v, w = (np.array(corner(*c), float) for c in ((0, 0), (picture.width, 0), (0, picture.height), picture.size))
        box = self._box([o, u, v, w], self._pad())
        if not box:
            return None, None
        inv = np.linalg.inv(np.column_stack([(u - o) / picture.width, (v - o) / picture.height]))
        org = inv @ (np.array(box[:2], float) - o)
        fine = 4 if abs(np.linalg.det(inv)) > 1.2 else 1  # transform() does not average when it shrinks
        out = picture.transform(((box[2] - box[0]) * fine, (box[3] - box[1]) * fine), Image.AFFINE,
                                (inv[0, 0] / fine, inv[0, 1] / fine, org[0], inv[1, 0] / fine, inv[1, 1] / fine, org[1]), Image.BILINEAR)
        return box, out.reduce(fine) if fine > 1 else out

    def _text(self, text, x, y, max_width, stroke):
        text = str(text)
        ss = _SS * max(0.25, math.sqrt(abs(self._m[0] * self._m[3] - self._m[1] * self._m[2])))
        font = _font(self.font, ss)
        width, size = font.getlength(text), font.size
        asc, desc = font.getmetrics()
        left = {"center": width / 2, "right": width, "end": width}.get(self.text_align, 0)
        base = {"middle": 0.26, "top": 0.8, "hanging": 0.75, "bottom": -0.21, "ideographic": -0.21}.get(self.text_baseline, 0) * size
        pad = int(size * 0.3 + self.line_width * ss) + 2
        m = Image.new("L", (int(width) + 2 * pad + 1, asc + desc + 2 * pad))
        draw = functools.partial(ImageDraw.Draw(m).text, (pad, pad + asc), text, font=font, anchor="ls")
        if stroke:
            k = max(1, round(self.line_width * ss / 2))
            draw(fill=255, stroke_width=k, stroke_fill=255)
            body = Image.new("L", m.size)
            ImageDraw.Draw(body).text((pad, pad + asc), text, font=font, anchor="ls", fill=255)
            m = ImageChops.subtract(m, body.filter(ImageFilter.MinFilter(2 * min(k, 12) + 1)))
        else:
            draw(fill=255)
        sx = max_width * ss / width if max_width and width / ss > max_width else 1
        box, mask = self._place(m, lambda u, v: self._pt(x + (u - pad - left) / ss * sx, y + (v - pad - asc + base) / ss))
        self._paint(box, mask, self.stroke_style if stroke else self.fill_style)

    def fill_text(self, text, x, y, max_width=None):
        self._text(text, x, y, max_width, False)

    def stroke_text(self, text, x, y, max_width=None):
        self._text(text, x, y, max_width, True)

    # pictures
    def draw_image(self, image, x, y, w=None, h=None):
        """image: PIL image, Canvas, or an object with image() (Texture)."""
        image = (image if isinstance(image, Image.Image) else image.image if isinstance(image, Canvas) else image.image()).convert("RGBA")
        w, h = w or image.width, h or image.height
        box, src = self._place(image, lambda u, v: self._pt(x + u / image.width * w, y + v / image.height * h))
        if not box:
            return
        a = src.getchannel("A").point([int(i * self.global_alpha + 0.5) for i in range(256)])
        src.putalpha(a if self._clip is None else ImageChops.multiply(a, self._clip.crop(box)))
        self._composite(box, src)

    def get_image_data(self, x=0, y=0, w=None, h=None):
        """Array (h, w, 4) uint8, writable."""
        return np.array(self.image.crop((x, y, x + (w or self.image.width), y + (h or self.image.height))))

    def put_image_data(self, array, x=0, y=0):
        self.image.paste(Image.fromarray(np.asarray(array, np.uint8), "RGBA"), (x, y))
