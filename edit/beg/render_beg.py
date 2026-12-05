"""AFFILIATE BEG -- ADEGAN 7 preview (vertical 1080x1920, TikTok/Reels).
usage: python3 render_beg.py SRCDIR TRACKS.json OUTDIR [--final]
  SRCDIR: A.mp4 (= Drive IMG_6364.MOV) and B.mp4 (= Drive IMG_6365.MOV), upright, no audio.
  TRACKS: output of track_beg.py.

Source has no voice-over (A = room background song only, B = room noise), so the edit is music + SFX + motion text.
Cuts are placed on the beat of the 109 BPM music bed (1 beat = 0.55 s).
"""
import json, math, os, subprocess, sys, wave
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SRCDIR, TRK, OUT = sys.argv[1:4]
FINAL = "--final" in sys.argv
NOMUSIC = "--no-music" in sys.argv   # SFX only: add the song inside TikTok/CapCut
W, H, FPS, SR = 1080, 1920, 30, 48000
T = json.load(open(TRK))
os.makedirs(OUT, exist_ok=True)

CHOC = (59, 36, 24); CREAM = (250, 240, 226); YEL = (255, 206, 46); WHITE = (255, 255, 255); BLACK = (12, 8, 6)
FD = "/usr/share/fonts/opentype/inter/"
F_BL, F_XB, F_B = FD + "Inter-Black.otf", FD + "Inter-ExtraBold.otf", FD + "Inter-Bold.otf"
_fc = {}
def font(p, s):
    if (p, s) not in _fc: _fc[(p, s)] = ImageFont.truetype(p, s)
    return _fc[(p, s)]
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def eo(x): x = clamp(x); return 1 - (1 - x) ** 3
def eio(x): x = clamp(x); return x * x * (3 - 2 * x)
def eob(x, k=1.9):
    x = clamp(x); c3 = k + 1; return 1 + c3 * (x - 1) ** 3 + k * (x - 1) ** 2

# ------------------------------------------------------------------ edit decision list
BEAT = 0.55
#            kind     clip  src frame0  n frames
SEGS = [dict(kind="hook", clip="A", f0=24, n=66),     # 0.00-2.20  push-in sweep (IMG_6364 0.8-3.0)
        dict(kind="feat", clip="B", f0=0, n=66),      # 2.20-4.40  front hero, side pocket + quilt callouts (IMG_6365 0.0-2.2)
        dict(kind="zips", clip="A", f0=90, n=66),     # 4.40-6.60  3/4 close, zips (IMG_6364 3.0-5.2)
        dict(kind="logo", clip="B", f0=9, n=50),      # 6.60-8.27  macro on BAGSMART logo (IMG_6365 0.3-1.97)
        dict(kind="cta", clip="B", f0=9, n=113)]      # 8.27-12.03 CTA on frozen hero frame
t = 0
for s in SEGS: s["o0"] = t; t += s["n"]
NF = t; DUR = NF / FPS

def track(clip, name, i):
    v = T[clip][name]; return np.array(v[min(max(i, 0), len(v) - 1)], np.float32)

# ------------------------------------------------------------------ source frames + grade
def read_seg(clip, f0, n):
    cap = cv2.VideoCapture(os.path.join(SRCDIR, f"{clip}.mp4")); cap.set(cv2.CAP_PROP_POS_FRAMES, f0); last = None
    for _ in range(n):
        ok, f = cap.read()
        if not ok: f = last
        last = f; yield f
    cap.release()
CURVE = np.clip((np.arange(256) / 255 - 0.5) * 1.12 + 0.5 + 0.015, 0, 1)          # mild contrast
CURVE = (255 * (CURVE - 0.06 * np.sin(2 * np.pi * CURVE) * 0.5)).clip(0, 255).astype(np.uint8)
yy, xx = np.mgrid[0:H, 0:W]; VIG = (1 - 0.28 * (((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.75)) ** 2)).clip(0.6, 1)[..., None].astype(np.float32)
def grade(bgr):
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32); hsv[..., 1] *= 1.10
    bgr = cv2.cvtColor(hsv.clip(0, 255).astype(np.uint8), cv2.COLOR_HSV2BGR)
    bgr = cv2.LUT(bgr, CURVE).astype(np.float32); bgr[..., 2] *= 1.03; bgr[..., 0] *= 0.97      # slightly warm
    return (bgr * VIG).clip(0, 255).astype(np.uint8)

def frame_at(bgr, c, z, shake=(0, 0), blur=0):
    """zoom z about source point c, c lands at screen centre (clamped so the frame stays filled)"""
    hw, hh = W / 2 / z, H / 2 / z
    cx = clamp(float(c[0]), hw, W - hw); cy = clamp(float(c[1]), hh, H - hh)
    M = np.float32([[z, 0, W / 2 - cx * z + shake[0]], [0, z, H / 2 - cy * z + shake[1]]])
    out = cv2.warpAffine(bgr, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    if blur > 0.5:
        k = int(blur) * 2 + 1; out = cv2.filter2D(out, -1, np.ones((1, k), np.float32) / k)   # horizontal whip blur
    return out, M

def to_screen(M, p): return (M[0, 0] * p[0] + M[0, 2], M[1, 1] * p[1] + M[1, 2])

# ------------------------------------------------------------------ sprites
_sc = {}
def text_sprite(txt, fp, size, fill, stroke=10, sfill=BLACK, shadow=True):
    key = (txt, fp, size, fill, stroke, sfill, shadow)
    if key in _sc: return _sc[key]
    f = font(fp, size); bb = f.getbbox(txt, stroke_width=stroke); w, h = bb[2] - bb[0] + 40, bb[3] - bb[1] + 40
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if shadow:
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0)); ImageDraw.Draw(sh).text((20 - bb[0] + 6, 20 - bb[1] + 9), txt, font=f, fill=(0, 0, 0, 150),
                                                                            stroke_width=stroke, stroke_fill=(0, 0, 0, 150))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(6))); d = ImageDraw.Draw(im)
    d.text((20 - bb[0], 20 - bb[1]), txt, font=f, fill=fill, stroke_width=stroke, stroke_fill=sfill)
    _sc[key] = im; return im

def pill_sprite(txt, size, bg, fg, padx=34, pady=18, fp=F_XB, icon=None):
    key = ("pill", txt, size, bg, fg, icon)
    if key in _sc: return _sc[key]
    f = font(fp, size); bb = f.getbbox(txt); tw_, th = bb[2] - bb[0], bb[3] - bb[1]
    iw = int(size * 1.25) if icon else 0
    w, h = tw_ + 2 * padx + iw, th + 2 * pady
    im = Image.new("RGBA", (w + 24, h + 30), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle((12, 20, 12 + w, 20 + h), h // 2, fill=(0, 0, 0, 120))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(7))); d = ImageDraw.Draw(im)
    d.rounded_rectangle((12, 12, 12 + w, 12 + h), h // 2, fill=bg)
    if icon == "cart": draw_cart(d, 12 + padx, 12 + pady + th * 0.02, th * 1.0, fg)
    d.text((12 + padx + iw - bb[0], 12 + pady - bb[1]), txt, font=f, fill=fg)
    _sc[key] = im; return im

def draw_cart(d, x, y, s, col):
    lw = max(4, int(s * 0.13))
    d.line([(x, y + s * 0.05), (x + s * 0.18, y + s * 0.05), (x + s * 0.32, y + s * 0.68), (x + s * 0.9, y + s * 0.68)], fill=col, width=lw, joint="curve")
    d.polygon([(x + s * 0.24, y + s * 0.2), (x + s * 1.0, y + s * 0.2), (x + s * 0.9, y + s * 0.55), (x + s * 0.31, y + s * 0.55)], fill=col)
    for cx in (0.38, 0.84):
        r = s * 0.1; d.ellipse((x + s * cx - r, y + s * 0.88 - r, x + s * cx + r, y + s * 0.88 + r), fill=col)

def put(img, spr, cx, cy, scale=1.0, alpha=1.0, rot=0.0):
    if alpha <= 0.01 or scale <= 0.01: return
    s = spr
    if abs(scale - 1) > 1e-3: s = s.resize((max(1, int(s.width * scale)), max(1, int(s.height * scale))), Image.LANCZOS)
    if abs(rot) > 0.05: s = s.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 0.999:
        a = s.getchannel("A").point(lambda v: int(v * alpha)); s = s.copy(); s.putalpha(a)
    img.paste(s, (int(cx - s.width / 2), int(cy - s.height / 2)), s)

def slam(t, t0, dur=0.28):
    """scale/alpha for a text slam-in at t0"""
    if t < t0: return 0, 0
    x = (t - t0) / dur; return 1.0 + 0.7 * (1 - eob(x, 2.4)) if x < 1 else 1.0, clamp(x * 3)

def callout(img, t, t0, t1, anchor, label_xy, txt, line_delay=0.0):
    """dot on anchor (tracked) + leader line drawn to a label pill"""
    if t < t0 or t > t1 + 0.25: return
    out = clamp((t1 + 0.25 - t) / 0.25)
    d = ImageDraw.Draw(img, "RGBA"); ax, ay = anchor; lx, ly = label_xy
    k = eo((t - t0) / 0.25)
    r = 13 * eob((t - t0) / 0.3)
    pr = 13 + 34 * (((t - t0) * 1.4) % 1.0); pa = int(200 * (1 - ((t - t0) * 1.4) % 1.0) * out)
    d.ellipse((ax - pr, ay - pr, ax + pr, ay + pr), outline=(255, 255, 255, pa), width=4)
    lk = eo((t - t0 - 0.12 - line_delay) / 0.3)
    if lk > 0:
        ex, ey = ax + (lx - ax) * lk, ay + (ly - ay) * lk
        d.line([(ax, ay), (ex, ey)], fill=(0, 0, 0, int(110 * out)), width=9)
        d.line([(ax, ay), (ex, ey)], fill=(255, 255, 255, int(255 * out)), width=5)
    d.ellipse((ax - r - 4, ay - r - 4, ax + r + 4, ay + r + 4), fill=(*CHOC, int(255 * out)))
    d.ellipse((ax - r, ay - r, ax + r, ay + r), fill=(*YEL, int(255 * out)))
    ps = (t - t0 - 0.3 - line_delay) / 0.3
    if ps > 0 and txt: put(img, pill_sprite(txt, 50, CREAM, CHOC), lx, ly, eob(ps, 2.2) * (0.9 + 0.1 * out), out)

def shine(img, t, t0, box, dur=0.6):
    x = (t - t0) / dur
    if not 0 <= x <= 1: return
    x0, y0, x1, y1 = box; band = Image.new("L", (img.width, img.height), 0); d = ImageDraw.Draw(band)
    cx = x0 - 180 + (x1 - x0 + 360) * eio(x)
    d.polygon([(cx - 60, y1), (cx + 10, y1), (cx + 110, y0), (cx + 40, y0)], fill=170)
    band = band.filter(ImageFilter.GaussianBlur(18))
    m = Image.new("L", band.size, 0); ImageDraw.Draw(m).rectangle(box, fill=255)
    m = m.filter(ImageFilter.GaussianBlur(40)).point(lambda v: v * 0.7)
    band = Image.composite(band, Image.new("L", band.size, 0), m)
    img.paste(Image.new("RGB", img.size, (255, 250, 235)), (0, 0), band)

# ------------------------------------------------------------------ video
TR = 4   # frames of whip blur / punch at each cut
def render_video(path):
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "medium" if FINAL else "veryfast", "-crf", "17" if FINAL else "21",
                            "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    hero = None
    for si, s in enumerate(SEGS):
        frames = list(read_seg(s["clip"], s["f0"], 1 if s["kind"] == "cta" else s["n"]))
        if s["kind"] == "cta": frames = frames * s["n"]
        for j, src in enumerate(frames):
            gi = s["o0"] + j; t = gi / FPS; lt = j / FPS; si_ = s["f0"] + (0 if s["kind"] == "cta" else j)
            src = grade(src)
            # cut transition: incoming frames start punched-in + blurred, outgoing last frames blur
            pin = 1 - eo(j / TR) if si > 0 and j < TR else 0.0
            pout = eo((j - (s["n"] - 2)) / 2) if si < len(SEGS) - 1 and j >= s["n"] - 2 else 0.0
            blur = 38 * pin + 30 * pout; shake = (0, 0)
            body = track(s["clip"], "body", si_)
            if s["kind"] == "hook":
                z = 1.32 - 0.24 * eo(lt / 0.35) + 0.08 * eio(lt / 2.2)
                c = body * 0.6 + np.array([540, 960]) * 0.4 + np.array([0, -90])
                for ts in (0.12, 0.45):
                    if 0 <= t - ts < 0.18: a = (1 - (t - ts) / 0.18) * 16; shake = (a * math.sin(t * 190), a * math.cos(t * 150))
            elif s["kind"] == "feat":
                z = 1.04 + 0.07 * eio(lt / 2.2); c = body + np.array([0, -70])
            elif s["kind"] == "zips":
                z = 1.14 + 0.06 * eio(lt / 2.2); c = body * 0.8 + track("A", "zip1", si_) * 0.2 + np.array([10, -40])
            elif s["kind"] == "logo":
                z = 2.15 + 0.3 * eio(lt / 1.67); c = track("B", "logo", si_) + np.array([0, -40])
            else:
                z = 1.0 + 0.07 * eio(lt / 3.8); c = body + np.array([0, 60])
            z *= 1 + 0.12 * pin
            fr, M = frame_at(src, c, z, shake, blur)
            img = Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
            P = lambda name: to_screen(M, track(s["clip"], name, si_))

            if s["kind"] == "hook":
                sc, al = slam(t, 0.12); oo = clamp((2.12 - t) / 0.12)
                put(img, text_sprite("SIMPLE TAPI", F_BL, 112, WHITE), W / 2, 330, sc, al * oo)
                sc, al = slam(t, 0.45)
                put(img, text_sprite("NAMPAK MAHAL", F_BL, 116, YEL), W / 2, 470, sc, al * oo, rot=-3 * clamp((t - 0.45) / 0.2))
                if t > 0.85: put(img, pill_sprite("BAGSMART · QUILTED BACKPACK", 34, CHOC, CREAM, 26, 14, F_B), W / 2, 610,
                                 eob((t - 0.85) / 0.3), oo)
            elif s["kind"] == "feat":
                callout(img, t, 2.32, 3.45, P("side"), (770, 520), "POKET TEPI")
                callout(img, t, 3.05, 4.32, P("quilt"), (330, 380), "CORAK QUILTED")
            elif s["kind"] == "zips":
                lab = (W / 2, 400)
                for k, (nm, t0) in enumerate((("zip1", 4.55), ("zip3", 4.72), ("zip2", 4.89))):
                    callout(img, t, t0, 6.45, P(nm), lab, "")
                if t > 4.75: put(img, pill_sprite("BANYAK RUANG ZIP", 50, CREAM, CHOC), lab[0], lab[1], eob((t - 4.75) / 0.3, 2.2), clamp((6.7 - t) / 0.25))
            elif s["kind"] == "logo":
                lp = P("logo"); bx = (int(lp[0] - 330), int(lp[1] - 90), int(lp[0] + 330), int(lp[1] + 90))
                shine(img, t, 6.95, bx, 0.7)
                if t > 6.9:   # bracket corners around the logo
                    k = eo((t - 6.9) / 0.3); d = ImageDraw.Draw(img); x0, y0, x1, y1 = bx; L_ = 50
                    x0, x1 = lp[0] + (x0 - lp[0]) * (1.6 - 0.6 * k), lp[0] + (x1 - lp[0]) * (1.6 - 0.6 * k)
                    for (cx, cy, sx, sy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
                        d.line([(cx, cy + sy * L_), (cx, cy), (cx + sx * L_, cy)], fill=YEL, width=8, joint="curve")
                sc, al = slam(t, 6.72)
                put(img, text_sprite("JENAMA", F_XB, 64, WHITE, 8), W / 2, 330, sc, al)
                sc, al = slam(t, 6.9)
                put(img, text_sprite("BAGSMART", F_BL, 150, YEL, 12), W / 2, 450, sc, al)
            else:
                ov = Image.new("RGBA", img.size, (0, 0, 0, 0)); g = np.linspace(0, 1, H)[:, None]
                a = (np.clip((g - 0.45) / 0.55, 0, 1) ** 1.4 * 190 + np.clip((0.25 - g) / 0.25, 0, 1) * 110) * eo(lt / 0.4)
                ov.putalpha(Image.fromarray(np.repeat(a, W, 1).astype(np.uint8)))
                img.paste(Image.new("RGB", img.size, (14, 8, 4)), (0, 0), ov.getchannel("A"))
                sc, al = slam(t, 8.4)
                put(img, text_sprite("NAK BEG NI?", F_BL, 132, WHITE), W / 2, 360, sc, al)
                if t > 8.95:
                    pulse = 1 + 0.045 * math.sin((t - 8.95) * 2 * math.pi / (2 * BEAT)) if t > 9.4 else eob((t - 8.95) / 0.35, 2.2)
                    put(img, pill_sprite("TEKAN BEG KUNING", 66, YEL, CHOC, 46, 30, F_BL, icon="cart"), W / 2, 1290, pulse)
                if t > 9.5:
                    put(img, text_sprite("LINK PRODUK KAT BAWAH NI", F_XB, 52, WHITE, 7), W / 2, 1420, eob((t - 9.5) / 0.3), 1)
                if t > 9.8:   # bouncing arrow toward the product link (bottom-left on TikTok)
                    bo = 26 * abs(math.sin((t - 9.8) * math.pi / BEAT)); d = ImageDraw.Draw(img, "RGBA"); ax, ay = 210 - bo * 0.6, 1580 + bo
                    al = int(255 * clamp((t - 9.8) / 0.2))
                    d.line([(ax + 130, ay - 130), (ax + 14, ay - 14)], fill=(0, 0, 0, al // 2), width=34)
                    d.line([(ax + 130, ay - 130), (ax + 14, ay - 14)], fill=(*YEL, al), width=22)
                    d.polygon([(ax - 10, ay + 10), (ax + 95, ay - 6), (ax - 6, ay - 95)], fill=(*YEL, al))
            if not FINAL:
                ImageDraw.Draw(img).text((18, H - 40), f"PREVIEW  {t:05.2f}s", font=font(F_B, 24), fill=(255, 255, 255))
            enc.stdin.write(np.asarray(img, np.uint8).tobytes())
    enc.stdin.close(); enc.wait()

# ------------------------------------------------------------------ audio: original music bed + synth SFX
rng = np.random.default_rng(7)
NS = int(DUR * SR) + SR
def tt(d): return np.arange(int(d * SR)) / SR
def onepole(x, fc):
    a = 1 - math.exp(-2 * math.pi * fc / SR); y = np.zeros_like(x); acc = 0.0
    for i in range(len(x)): acc += a * (x[i] - acc); y[i] = acc
    return y
def nfreq(n): return 440 * 2 ** ((n - 69) / 12)
music = np.zeros(NS + SR * 4, np.float32)
CHORDS = [(60, 64, 67), (55, 59, 62), (57, 60, 64), (53, 57, 60)]   # C G Am F, one bar each
nbeats = int(DUR / BEAT) + 2
for b in range(nbeats):
    s0 = int(b * BEAT * SR); ch = CHORDS[(b // 4) % 4]
    q = tt(0.4); fk = 45 + 110 * np.exp(-q * 32)                                     # kick, 4 on the floor
    music[s0:s0 + len(q)] += np.sin(2 * np.pi * np.cumsum(fk) / SR) * np.exp(-q * 8) * 0.55
    if b % 2 == 1:                                                                    # clap on 2 & 4
        n_ = rng.standard_normal(int(0.2 * SR)).astype(np.float32); n_ = n_ - onepole(n_, 1200)
        env = np.exp(-tt(0.2) * 20); env[:int(0.012 * SR)] *= 1.6
        music[s0:s0 + len(n_)] += n_ * env * 0.22
    for h in range(2):                                                                # off-beat hats
        hs = s0 + int((h * 0.5 + 0.5) * BEAT * SR) if h == 0 else s0 + int(0.25 * BEAT * SR); hn = rng.standard_normal(int(0.06 * SR)).astype(np.float32)
        music[hs:hs + len(hn)] += np.diff(hn, prepend=0) * np.exp(-tt(0.06) * 70) * (0.13 if h == 0 else 0.05)
    bq = tt(BEAT * 0.45)                                                              # bass: root on beat, octave on the &
    for o, mul in ((0, 1), (0.5, 2)):
        bs = s0 + int(o * BEAT * SR); f = nfreq(ch[0] - 24) * mul
        music[bs:bs + len(bq)] += np.tanh(2.2 * np.sin(2 * np.pi * f * bq)) * np.exp(-bq * 4) * 0.16 * np.minimum(1, bq * 200)
    if b % 4 in (0, 2):                                                               # pluck chord stabs
        for k, nn in enumerate(ch):
            pq = tt(0.5); f = nfreq(nn + 12)
            music[s0 + int(0.5 * BEAT * SR) * (b % 4 == 2):][:len(pq)] += (np.sin(2 * np.pi * f * pq) + 0.3 * np.sin(4 * np.pi * f * pq)) * np.exp(-pq * 7) * 0.06
music = music[:NS]
music *= np.clip((DUR + 0.6 - np.arange(NS) / SR) / 0.6, 0, 1)                      # short tail after the end
music /= np.max(np.abs(music)) + 1e-6

def whoosh(dd=0.45, up=True):
    x = rng.standard_normal(int(dd * SR)).astype(np.float32); out = np.zeros_like(x); y = 0.0
    for i in range(len(x)):
        p = i / len(x); fc = 300 + 5200 * (p if up else 1 - p); al = 1 - math.exp(-2 * math.pi * fc / SR); y += al * (x[i] - y); out[i] = y
    return out * np.sin(np.pi * np.linspace(0, 1, len(out))) ** 2 * 0.9
def pop():
    q = tt(0.09); fq = 900 * np.exp(-q * 25) + 350; return (np.sin(2 * np.pi * np.cumsum(fq) / SR) * np.exp(-q * 45) * 0.6).astype(np.float32)
def boom():
    q = tt(0.9); fq = 85 * np.exp(-q * 4) + 38
    s = np.sin(2 * np.pi * np.cumsum(fq) / SR) * np.exp(-q * 4.5); s[:400] += rng.standard_normal(400) * np.linspace(0.6, 0, 400); return (s * 0.9).astype(np.float32)
def tick():
    q = tt(0.03); return (rng.standard_normal(len(q)) * np.exp(-q * 200) * 0.5).astype(np.float32)
def sparkle():
    q = tt(0.9); s = np.zeros(len(q), np.float32)
    for k, f in enumerate((2093, 2637, 3136, 4186)):
        o = int(k * 0.07 * SR); qq = q[:len(q) - o]; s[o:] += np.sin(2 * np.pi * f * qq) * np.exp(-qq * 6) * 0.14
    return s
def kaching():
    q = tt(1.0); s = (np.sin(2 * np.pi * 1760 * q) + 0.6 * np.sin(2 * np.pi * 2637 * q) + 0.3 * np.sin(2 * np.pi * 3520 * q)) * np.exp(-q * 4.5) * 0.22
    s[:int(0.05 * SR)] += rng.standard_normal(int(0.05 * SR)) * np.exp(-tt(0.05) * 60) * 0.5
    s2 = np.zeros_like(s); o = int(0.08 * SR); s2[o:] = s[:-o] * 0.7; return (s + s2).astype(np.float32)
def riser(dd=0.8):
    q = tt(dd); fq = 250 + 1500 * (q / dd) ** 2
    return ((np.sin(2 * np.pi * np.cumsum(fq) / SR) * 0.15 + rng.standard_normal(len(q)) * 0.07) * (q / dd) ** 2).astype(np.float32)
WH, WHD, POP, BOOM, TICK = whoosh(0.4), whoosh(0.5, False), pop(), boom(), tick()
sfx = np.zeros(NS, np.float32); cues = []
def cue(name, sig, at, g):
    o = int(at * SR)
    if o < 0: sig = sig[-o:]; o = 0
    m = min(len(sig), NS - o)
    if m > 0: sfx[o:o + m] += sig[:m] * g
    cues.append((round(at, 2), name))
cue("boom (hook: SIMPLE TAPI)", BOOM, 0.12, 0.8); cue("whoosh (hook)", WH, 0.0, 0.3)
cue("pop + boom (NAMPAK MAHAL)", POP, 0.45, 0.6); cue("", BOOM, 0.45, 0.45)
cue("pop (tag BAGSMART)", POP, 0.85, 0.4)
for s in SEGS[1:]:
    cue(f"whoosh (cut -> {s['kind']})", WH, s["o0"] / FPS - 0.22, 0.42)
cue("pop (poket tepi)", POP, 2.32, 0.55); cue("tick (garisan)", TICK, 2.5, 0.5); cue("pop (label)", POP, 2.62, 0.45)
cue("pop (corak quilted)", POP, 3.05, 0.55); cue("tick (garisan)", TICK, 3.22, 0.5); cue("pop (label)", POP, 3.35, 0.45)
for k, t0 in enumerate((4.55, 4.72, 4.89)): cue(f"pop (zip {k + 1})", POP, t0, 0.55)
cue("boom (JENAMA)", BOOM, 6.72, 0.4); cue("pop (BAGSMART)", POP, 6.9, 0.55); cue("sparkle (kilauan logo)", sparkle(), 6.95, 0.8)
cue("riser (ke CTA)", riser(0.6), 8.27 - 0.6, 0.45)
cue("boom (NAK BEG NI?)", BOOM, 8.4, 0.7); cue("ka-ching (butang beg kuning)", kaching(), 8.95, 0.75)
cue("pop (link)", POP, 9.5, 0.45); cue("pop (anak panah)", POP, 9.8, 0.35)

def wr(path, x):
    x = np.clip(x, -1, 1); x = np.stack([x, x], 1) if x.ndim == 1 else x
    ww = wave.open(path, "wb"); ww.setnchannels(2); ww.setsampwidth(2); ww.setframerate(SR); ww.writeframes((x * 32767).astype(np.int16).tobytes()); ww.close()

vid = os.path.join(OUT, "video_only.mp4")
render_video(vid)
wr(os.path.join(OUT, "music.wav"), music * (0.0 if NOMUSIC else 0.42)); wr(os.path.join(OUT, "sfx.wav"), sfx)
name = ("FINAL_BEG_ADEGAN7" if FINAL else "PREVIEW_BEG_ADEGAN7") + ("_SFX_SAHAJA" if NOMUSIC else "") + ".mp4"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", vid, "-i", os.path.join(OUT, "music.wav"), "-i", os.path.join(OUT, "sfx.wav"),
                "-filter_complex", f"[1][2]amix=inputs=2:normalize=0,loudnorm=I={-20 if NOMUSIC else -14}:TP=-1.2:LRA=11,alimiter=limit=0.93[a]",
                "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{DUR:.3f}", "-movflags", "+faststart",
                os.path.join(OUT, name)], check=True)
json.dump({"duration": round(DUR, 2), "segments": [{"kind": s["kind"], "clip": s["clip"], "src": [round(s["f0"] / FPS, 2), round((s["f0"] + s["n"]) / FPS, 2)],
           "out": [round(s["o0"] / FPS, 2), round((s["o0"] + s["n"]) / FPS, 2)]} for s in SEGS], "sfx": [c for c in cues if c[1]]},
          open(os.path.join(OUT, "timeline.json"), "w"), indent=1)
print("wrote", os.path.join(OUT, name), f"{DUR:.2f}s")
