#!/usr/bin/env python3
"""Astral Age Sprint — One Minute of Star Magic.

Original program that renders a 60-second vertical (720x1280) 80s New Age
space-magic fantasy pilot, fully procedurally: nebula skies, chrome geometry,
glowing sigils, crystals, and one hooded traveller who appears in the first
shot and returns in the last. No borrowed footage, art, music or characters.
Frames are rendered with numpy/PIL and piped to ffmpeg; the synth-pad audio
is generated with ffmpeg's sine sources. Everything is deterministic
(fixed seeds) so two runs produce byte-identical video given the same
ffmpeg build.
"""
import math
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 720, 1280
FPS = 12
DUR = 60
N_SCENES = 8
SCENE_LEN = DUR / N_SCENES          # 7.5 s
FRAMES_PER_SCENE = int(SCENE_LEN * FPS)  # 90
TOTAL_FRAMES = FPS * DUR            # 720

FONT_BIG = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_SMALL = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

# 80s New Age palette
DEEP = (16, 6, 42)
MAGENTA = (255, 46, 166)
CYAN = (0, 229, 255)
GOLD = (255, 215, 106)
VIOLET = (150, 80, 255)
PINK = (255, 120, 200)
CHROME_L = (223, 232, 242)
CHROME_D = (120, 135, 160)


def make_background(seed, top, mid, bot, blobs):
    """Vertical gradient + soft nebula blobs + horizon glow, as uint8 array."""
    rng = np.random.default_rng(seed)
    yy = np.linspace(0, 1, H)[:, None]
    xx = np.linspace(0, 1, W)[None, :]
    top = np.array(top, float)
    mid = np.array(mid, float)
    bot = np.array(bot, float)
    grad = np.zeros((H, W, 3))
    for c in range(3):
        upper = top[c] + (mid[c] - top[c]) * np.clip(yy * 2, 0, 1)
        lower = mid[c] + (bot[c] - mid[c]) * np.clip(yy * 2 - 1, 0, 1)
        grad[:, :, c] = np.where(yy < 0.5, upper, lower)
    # nebula blobs: gaussian puffs of colour
    for (bx, by, br, col, amp) in blobs:
        g = np.exp(-(((xx - bx) ** 2) + ((yy - by) ** 2) * 2.2) / (2 * br * br))
        for c in range(3):
            grad[:, :, c] += g * col[c] * amp
    # horizon glow band
    hy = 0.78
    glow = np.exp(-((yy - hy) ** 2) / (2 * 0.03 ** 2))
    for c, col in enumerate((255, 140, 90)):
        grad[:, :, c] += glow * col * 0.35
    # vignette
    vx = np.exp(-(((xx - 0.5) ** 2) * 2.2 + ((yy - 0.5) ** 2) * 1.4))
    grad *= (0.55 + 0.45 * vx)[:, :, None]
    # stars baked into the background (fixed positions, twinkle added per frame)
    stars = []
    for _ in range(260):
        stars.append((float(rng.uniform(0, W)), float(rng.uniform(0, H)),
                      float(rng.uniform(0.4, 1.0)), float(rng.uniform(1, 6))))
    return np.clip(grad, 0, 255).astype(np.uint8), stars


def draw_stars(draw, stars, t):
    for (x, y, b, sp) in stars:
        tw = 0.55 + 0.45 * math.sin(t * sp + x * 0.05)
        v = int(255 * b * tw)
        r = 2 if b > 0.85 else 1
        draw.ellipse([x - r, y - r, x + r, y + r], fill=(v, v, min(255, v + 20)))


def draw_traveller(overlay, cx, base_y, scale, rim=CYAN, staff=True, glow=1.0):
    """Hooded traveller silhouette, original character. base_y = cloak hem."""
    d = ImageDraw.Draw(overlay)
    s = scale
    top_y = base_y - 300 * s
    # cloak
    cloak = [(cx - 62 * s, base_y), (cx + 62 * s, base_y),
             (cx + 30 * s, top_y + 70 * s), (cx - 30 * s, top_y + 70 * s)]
    d.polygon(cloak, fill=(14, 7, 34, 255))
    # hood
    d.ellipse([cx - 36 * s, top_y, cx + 36 * s, top_y + 72 * s],
              fill=(14, 7, 34, 255))
    # face shadow
    d.ellipse([cx - 20 * s, top_y + 22 * s, cx + 20 * s, top_y + 58 * s],
              fill=(4, 2, 12, 255))
    # glowing eyes
    for ex in (-9, 9):
        d.ellipse([cx + ex * s - 3, top_y + 36 * s, cx + ex * s + 3, top_y + 42 * s],
                  fill=(255, 215, 106, 255))
    # rim light on the left edge
    d.line([(cx - 62 * s, base_y), (cx - 30 * s, top_y + 70 * s)],
           fill=rim + (255,), width=max(2, int(3 * s)))
    d.arc([cx - 36 * s, top_y, cx + 36 * s, top_y + 72 * s],
          start=140, end=260, fill=rim + (255,), width=max(2, int(3 * s)))
    if staff:
        sx = cx + 58 * s
        d.line([(sx, base_y), (sx, top_y - 30 * s)], fill=(90, 70, 120, 255),
               width=max(3, int(5 * s)))
        ox, oy = sx, top_y - 44 * s
        for rr, alpha in ((34, 60), (22, 110), (12, 200)):
            a = int(alpha * glow)
            d.ellipse([ox - rr * s, oy - rr * s, ox + rr * s, oy + rr * s],
                      fill=GOLD + (a,))
        d.ellipse([ox - 8 * s, oy - 8 * s, ox + 8 * s, oy + 8 * s],
                  fill=(255, 250, 220, 255))


def draw_sigil(overlay, cx, cy, radius, angle, colour=CYAN):
    d = ImageDraw.Draw(overlay)
    d.ellipse([cx - radius, cy - radius, cx + radius, cy + radius],
              outline=colour + (230,), width=4)
    d.ellipse([cx - radius * 0.72, cy - radius * 0.72,
               cx + radius * 0.72, cy + radius * 0.72],
              outline=colour + (160,), width=2)
    for k in range(12):
        a = angle + k * math.pi / 6
        x1 = cx + math.cos(a) * radius * 0.72
        y1 = cy + math.sin(a) * radius * 0.72
        x2 = cx + math.cos(a) * radius
        y2 = cy + math.sin(a) * radius
        d.line([(x1, y1), (x2, y2)], fill=colour + (200,), width=3)
        d.ellipse([x2 - 5, y2 - 5, x2 + 5, y2 + 5], fill=GOLD + (255,))
    d.ellipse([cx - radius * 0.3, cy - radius * 0.3,
               cx + radius * 0.3, cy + radius * 0.3],
              outline=GOLD + (220,), width=3)


def draw_pyramid(d, cx, cy, size):
    """Chrome pyramid: three faces + highlight."""
    apex = (cx, cy - size)
    bl = (cx - size * 0.85, cy + size * 0.55)
    br = (cx + size * 0.85, cy + size * 0.55)
    base = (cx, cy + size * 0.55)
    d.polygon([apex, bl, base], fill=(110, 125, 155))
    d.polygon([apex, base, br], fill=(200, 212, 228))
    d.polygon([bl, br, base], fill=(70, 82, 105))
    d.line([apex, bl], fill=(255, 255, 255), width=3)
    d.line([apex, br], fill=(255, 255, 255), width=2)


def draw_crystal(d, x, y, w, h, colour):
    pts = [(x, y - h), (x + w * 0.5, y - h * 0.25), (x + w * 0.35, y),
           (x - w * 0.35, y), (x - w * 0.5, y - h * 0.25)]
    d.polygon(pts, fill=colour)
    d.line([(x, y - h), (x, y)], fill=(255, 255, 255), width=2)


def draw_planet(d, cx, cy, r):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(168, 90, 205))
    for k, col in enumerate(((140, 60, 180), (190, 120, 220), (120, 50, 160))):
        d.ellipse([cx - r, cy - r + k * r * 0.55, cx + r, cy - r * 0.5 + k * r * 0.55],
                  fill=col)
    # ring: rotated ellipse as polyline
    pts = []
    for a in np.linspace(0, 2 * math.pi, 120):
        px = cx + math.cos(a) * r * 1.7
        py = cy + math.sin(a) * r * 0.42
        pts.append((px, py))
    d.line(pts + [pts[0]], fill=GOLD, width=5)
    d.ellipse([cx - r * 0.55, cy - r * 0.55, cx + r * 0.55, cy + r * 0.55],
              fill=(200, 130, 230))


def draw_title(d, text, y, size=64, colour=(255, 240, 200)):
    font = ImageFont.truetype(FONT_BIG, size)
    bbox = d.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    d.text(((W - tw) / 2, y), text, font=font, fill=colour + (255,),
           stroke_width=2, stroke_fill=(20, 5, 40, 255))


def draw_subtitle(d, text, y, size=26, colour=(200, 230, 255)):
    font = ImageFont.truetype(FONT_SMALL, size)
    bbox = d.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    d.text(((W - tw) / 2, y), text, font=font, fill=colour + (230,))


SCENES = [
    # (top, mid, bot, blobs) per scene
    ((10, 4, 30), (60, 10, 90), (20, 8, 50),
     [(0.3, 0.25, 0.30, (200, 60, 160), 0.55), (0.75, 0.45, 0.35, (40, 120, 220), 0.5),
      (0.55, 0.15, 0.22, (255, 120, 60), 0.35)]),
    ((16, 6, 42), (90, 20, 110), (24, 10, 60),
     [(0.7, 0.3, 0.32, (0, 180, 220), 0.5), (0.25, 0.6, 0.3, (220, 60, 160), 0.45)]),
    ((8, 4, 36), (70, 14, 100), (18, 8, 54),
     [(0.5, 0.4, 0.4, (150, 60, 255), 0.55), (0.2, 0.2, 0.25, (255, 60, 140), 0.4)]),
    ((12, 6, 44), (50, 30, 120), (30, 10, 66),
     [(0.6, 0.55, 0.35, (0, 200, 200), 0.5), (0.3, 0.25, 0.28, (255, 100, 180), 0.45)]),
    ((6, 4, 28), (80, 16, 100), (22, 8, 56),
     [(0.4, 0.35, 0.38, (220, 50, 150), 0.6), (0.8, 0.6, 0.3, (60, 140, 255), 0.5),
      (0.5, 0.1, 0.2, (255, 200, 90), 0.3)]),
    ((14, 6, 40), (66, 18, 96), (20, 10, 58),
     [(0.5, 0.3, 0.35, (255, 80, 160), 0.5), (0.75, 0.65, 0.3, (0, 190, 230), 0.45)]),
    ((10, 5, 34), (74, 16, 104), (26, 10, 62),
     [(0.5, 0.45, 0.4, (255, 160, 60), 0.55), (0.25, 0.2, 0.28, (150, 70, 255), 0.5)]),
    ((10, 4, 30), (60, 10, 90), (20, 8, 50),
     [(0.3, 0.25, 0.30, (200, 60, 160), 0.55), (0.75, 0.45, 0.35, (40, 120, 220), 0.5),
      (0.55, 0.15, 0.22, (255, 120, 60), 0.35)]),
]


def render_scene_frame(scene, t_local, bg, stars):
    """t_local: seconds inside the scene (0..7.5). Returns RGB bytes."""
    img = Image.fromarray(bg).convert("RGBA")
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    bob = math.sin(t_local * 1.4) * 6
    if scene == 0:
        draw_planet(d, 360, 420, 210)
        draw_traveller(overlay, 360, 1080 + bob, 1.15)
        draw_title(d, "ASTRAL AGE", 150, 72)
        draw_subtitle(d, "EPISODE 1  •  ONE MINUTE OF STAR MAGIC", 240, 26)
        draw_stars(ImageDraw.Draw(overlay), stars, t_local)
    elif scene == 1:
        draw_pyramid(d, 360, 620, 260)
        draw_crystal(d, 150, 1150, 90, 260, (0, 200, 220))
        draw_crystal(d, 590, 1150, 70, 200, (255, 90, 180))
        draw_traveller(overlay, 200 + t_local * 22, 1150, 0.95,
                        rim=MAGENTA, staff=False)
        draw_stars(ImageDraw.Draw(overlay), stars, t_local)
    elif scene == 2:
        draw_sigil(overlay, 360, 600, 250, t_local * 0.35)
        d.ellipse([360 - 150, 600 - 150, 360 + 150, 600 + 150],
                  fill=(120, 40, 200, 90))
        draw_traveller(overlay, 360, 1180 + bob, 1.0, rim=VIOLET)
        draw_stars(ImageDraw.Draw(overlay), stars, t_local)
    elif scene == 3:
        for (x, h, col) in ((120, 300, (0, 210, 230)), (300, 420, (150, 90, 255)),
                            (480, 340, (255, 90, 170)), (620, 260, (0, 200, 190))):
            draw_crystal(d, x, 1180, 80, h, col)
        draw_traveller(overlay, 360, 1180 + bob, 1.05,
                        glow=1.0 + 0.4 * math.sin(t_local * 2.2))
        draw_stars(ImageDraw.Draw(overlay), stars, t_local)
    elif scene == 4:
        # shooting stars
        for k in range(3):
            tt = (t_local + k * 2.5) % 7.5
            x0 = 80 + k * 200 + tt * 60
            y0 = 180 + k * 120 + tt * 40
            d.line([(x0, y0), (x0 - 90, y0 - 45)], fill=(255, 240, 200, 220),
                   width=3)
        d.polygon([(0, 1280), (0, 1120), (720, 1060), (720, 1280)],
                  fill=(24, 10, 48, 255))
        draw_traveller(overlay, 360, 1120 + bob, 0.8, rim=CYAN, staff=False)
        draw_stars(ImageDraw.Draw(overlay), stars, t_local)
    elif scene == 5:
        for rr, col in ((300, CYAN), (220, MAGENTA), (150, GOLD)):
            pts = []
            for a in np.linspace(0, 2 * math.pi, 140):
                pts.append((360 + math.cos(a + t_local * 0.3) * rr,
                            600 + math.sin(a + t_local * 0.3) * rr * 0.45))
            d.line(pts + [pts[0]], fill=col + (200,), width=4)
        d.ellipse([360 - 55, 600 - 55, 360 + 55, 600 + 55], fill=GOLD + (255,))
        d.ellipse([360 - 80, 600 - 80, 360 + 80, 600 + 80],
                  outline=(255, 240, 180, 160), width=3)
        draw_traveller(overlay, 360, 1180 + bob, 1.0, rim=GOLD)
        draw_stars(ImageDraw.Draw(overlay), stars, t_local)
    elif scene == 6:
        # glowing doorway
        d.rectangle([260, 380, 460, 1080], outline=GOLD + (255,), width=6)
        d.rectangle([280, 400, 440, 1080], fill=(255, 220, 140, 110))
        for k in range(5):
            x = 300 + k * 30
            d.line([(x, 400), (x, 1080)], fill=(255, 240, 200, 90), width=4)
        draw_traveller(overlay, 360, 1080 + bob, 1.0, rim=GOLD)
        draw_stars(ImageDraw.Draw(overlay), stars, t_local)
    else:  # scene 7 — bookend: traveller returns, holding the star
        draw_planet(d, 360, 420, 210)
        draw_traveller(overlay, 360, 1080 + bob, 1.15)
        ox, oy = 360 + 58 * 1.15, 1080 + bob - 300 * 1.15 - 44 * 1.15
        for rr, alpha in ((60, 50), (40, 100), (26, 170)):
            d.ellipse([ox - rr, oy - rr, ox + rr, oy + rr], fill=GOLD + (alpha,))
        draw_title(d, "ASTRAL AGE", 150, 72)
        draw_subtitle(d, "THE TRAVELLER REMEMBERS  •  EPISODE 1", 240, 26)
        draw_stars(ImageDraw.Draw(overlay), stars, t_local)
    img.alpha_composite(overlay)
    return img.convert("RGB").tobytes()


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "video.mp4"
    backgrounds = [make_background(100 + i, *SCENES[i]) for i in range(N_SCENES)]
    ff = subprocess.Popen([
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "-",
        "-f", "lavfi", "-i",
        "sine=frequency=55:duration=60,volume=0.25",
        "-f", "lavfi", "-i",
        "sine=frequency=110:duration=60,volume=0.18",
        "-f", "lavfi", "-i",
        "sine=frequency=165.5:duration=60,volume=0.12",
        "-f", "lavfi", "-i",
        "sine=frequency=440:duration=60,volume=0.05",
        "-filter_complex",
        "[1:a][2:a][3:a][4:a]amix=inputs=4:normalize=0,"
        "tremolo=f=0.15:d=0.4,lowpass=f=1200,aformat=sample_fmts=fltp[a]",
        "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "medium",
        "-crf", "20", "-pix_fmt", "yuv420p", "-r", "24",
        "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart",
        out,
    ], stdin=subprocess.PIPE)
    for f in range(TOTAL_FRAMES):
        scene = min(f // FRAMES_PER_SCENE, N_SCENES - 1)
        t_local = (f % FRAMES_PER_SCENE) / FPS
        bg, stars = backgrounds[scene]
        ff.stdin.write(render_scene_frame(scene, t_local, bg, stars))
        if f % 120 == 0:
            print(f"frame {f}/{TOTAL_FRAMES}", flush=True)
    ff.stdin.close()
    rc = ff.wait()
    if rc != 0:
        raise SystemExit(f"ffmpeg failed rc={rc}")
    print("wrote", out)


if __name__ == "__main__":
    main()
