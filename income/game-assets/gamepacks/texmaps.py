"""Turn a material's float fields into the PBR map set, and write/read the PNG files.

Conventions:
  normal_gl  OpenGL / Y+ (green = surface faces up the image). Unity, Godot, Blender, three.js.
  normal_dx  DirectX / Y- (green inverted). Unreal.
  height     16-bit grayscale PNG, 0..65535, displacement midlevel 0.5.
  orm        R = ambient occlusion, G = roughness, B = metallic (Unreal, Godot ORM, glTF).
  metallic_smoothness  RGB = metallic, A = smoothness (1 - roughness) for Unity URP/Built-in.
"""

import io

import numpy as np
from PIL import Image

from .noise import blur

MAP_NAMES = ("basecolor", "normal_gl", "normal_dx", "roughness", "metallic", "height", "ao",
             "orm", "metallic_smoothness")


def normal_from_height(h, strength):
    """Tangent-space normals (OpenGL Y+) from a height field in [0, 1].

    strength = height range expressed in pixels of the tile (how tall the relief is).
    Wrap-around central differences, so the normal map tiles like the height map.
    Returns float array (H, W, 3) of unit vectors with z > 0.
    """
    hs = h * strength
    dx = (np.roll(hs, -1, axis=1) - np.roll(hs, 1, axis=1)) * 0.5
    dr = (np.roll(hs, -1, axis=0) - np.roll(hs, 1, axis=0)) * 0.5  # rows grow downwards
    nx = -dx
    ny = dr  # +Y is up the image, so the row derivative flips sign
    nz = np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    return np.stack([nx / ln, ny / ln, nz / ln], axis=-1)


def encode_normal(n):
    """Unit normals -> uint8 RGB (0..255, 128 = 0)."""
    return np.clip(np.rint((n * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)


def decode_normal(rgb):
    return rgb.astype(np.float64) / 255.0 * 2.0 - 1.0


def gl_to_dx(rgb):
    """DirectX copy: same map with the green channel inverted."""
    out = rgb.copy()
    out[..., 1] = 255 - out[..., 1]
    return out


def ambient_occlusion(h, size_ref, radii=(0.004, 0.012, 0.035), weights=(0.5, 0.3, 0.2),
                      strength=1.0, target_mean=0.82):
    """Cavity-style AO: how far each pixel sits below its blurred surroundings.

    radii are fractions of the tile size so 1K and 2K look the same. Returns 0..1
    (1 = open), scaled so the mean lands near target_mean.
    """
    occ = np.zeros_like(h)
    for r, w in zip(radii, weights):
        occ += w * np.clip(blur(h, r * size_ref) - h, 0.0, None)
    occ = occ / (np.percentile(occ, 99.5) + 1e-9)
    ao = 1.0 - np.clip(occ, 0.0, 1.0) * strength
    # gamma so the mean sits near the target
    m = float(ao.mean())
    if 0.05 < m < 0.999:
        g = np.log(target_mean) / np.log(m)
        g = float(np.clip(g, 0.25, 4.0))
        ao = ao ** g
    return np.clip(ao, 0.0, 1.0)


def to_u8(a):
    return np.clip(np.rint(np.asarray(a) * 255.0), 0, 255).astype(np.uint8)


def to_u16(a):
    return np.clip(np.rint(np.asarray(a) * 65535.0), 0, 65535).astype(np.uint16)


def build_maps(fields, normal_strength, size):
    """fields: dict with height, albedo (H,W,3 sRGB 0..1), roughness, metallic,
    optional ao_mul (extra occlusion 0..1) and opacity. Returns dict of uint8/uint16 arrays."""
    h = np.clip(fields["height"], 0.0, 1.0)
    n = normal_from_height(h, normal_strength * size / 2048.0)
    ngl = encode_normal(n)
    ao = ambient_occlusion(h, size, strength=fields.get("ao_strength", 1.0))
    if "ao_mul" in fields:
        ao = ao * fields["ao_mul"]
    rough = to_u8(fields["roughness"])
    metal = to_u8(fields["metallic"])
    ao8 = to_u8(ao)
    maps = {
        "basecolor": to_u8(fields["albedo"]),
        "normal_gl": ngl,
        "normal_dx": gl_to_dx(ngl),
        "roughness": rough,
        "metallic": metal,
        "height": to_u16(h),
        "ao": ao8,
        "orm": np.stack([ao8, rough, metal], axis=-1),
        "metallic_smoothness": np.stack([metal, metal, metal, 255 - rough], axis=-1),
    }
    if fields.get("opacity") is not None:
        maps["opacity"] = to_u8(fields["opacity"])
    return maps


def calm_origin(maps):
    """Row and column shifts that move the tile border to where neighbouring rows / columns
    differ least, judged by the worst map with the edge rule of the seam check
    (|first - last| <= 1.25 x mean interior difference + 0.5). The maps are periodic, so this
    only picks where the image starts: mortar joints and stone gaps that happen to lie on the
    border no longer sit on it. Returns (dy, dx) for np.roll."""
    shifts = []
    for axis in (0, 1):
        worst = None
        for a in maps.values():
            f = a.astype(np.float64)
            if f.ndim == 2:
                f = f[..., None]
            other = tuple(i for i in range(3) if i != axis)
            d = np.abs(f - np.roll(f, -1, axis=axis)).mean(axis=other)
            inner = (d.sum() - d) / (len(d) - 1)
            r = (d - 0.5) / np.maximum(inner, 1e-9)
            worst = r if worst is None else np.maximum(worst, r)
        k = int(np.argmin(worst))  # pair (k, k+1) becomes the border pair (last, first)
        shifts.append(-(k + 1))
    return shifts[0], shifts[1]


def roll_maps(maps, dy, dx):
    return {k: np.roll(a, (dy, dx), axis=(0, 1)) for k, a in maps.items()}


def downsample_maps(maps2k):
    """1K set as the exact 2x2 box average of the 2K set (normals re-normalised)."""
    out = {}
    for name, a in maps2k.items():
        if name in ("normal_gl", "normal_dx"):
            continue
        f = a.astype(np.float64)
        f = (f[0::2, 0::2] + f[1::2, 0::2] + f[0::2, 1::2] + f[1::2, 1::2]) / 4.0
        if a.dtype == np.uint16:
            out[name] = np.clip(np.rint(f), 0, 65535).astype(np.uint16)
        else:
            out[name] = np.clip(np.rint(f), 0, 255).astype(np.uint8)
    n = decode_normal(maps2k["normal_gl"])
    n = (n[0::2, 0::2] + n[1::2, 0::2] + n[0::2, 1::2] + n[1::2, 1::2]) / 4.0
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    out["normal_gl"] = encode_normal(n)
    out["normal_dx"] = gl_to_dx(out["normal_gl"])
    return out


def retro_basecolor(base_u8, size=256, colors=32):
    """Low-res colour set for retro / PS1-style games: area-average down, then a
    32-colour palette with no dithering."""
    img = Image.fromarray(base_u8, "RGB").resize((size, size), Image.Resampling.BOX)
    q = img.quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    return q.convert("RGB")


def to_image(name, a):
    if a.dtype == np.uint16:
        return Image.fromarray(a)  # uint16 2-D arrays become mode I;16
    if a.ndim == 2:
        return Image.fromarray(a, "L")
    if a.shape[-1] == 3:
        return Image.fromarray(a, "RGB")
    return Image.fromarray(a, "RGBA")


def png_bytes(img, level=9):
    buf = io.BytesIO()
    img.save(buf, format="PNG", compress_level=level)
    return buf.getvalue()


def load_png(data):
    """PNG bytes or path -> numpy array (16-bit stays 16-bit)."""
    img = Image.open(io.BytesIO(data) if isinstance(data, (bytes, bytearray)) else data)
    img.load()
    if img.mode in ("I;16", "I;16B", "I;16L"):
        return np.array(img, dtype=np.uint16), img.mode
    if img.mode == "I":
        return np.array(img).astype(np.uint16), img.mode
    return np.array(img), img.mode
