"""Bina video "Kipas Jet Pejuang" (9:16, 1080x1920, 30fps).

Gambar babak: scenes/<nama>.png (resolusi penuh). Jika tiada, guna thumbs/<nama>.png
(lakaran kecil) dan cop "DRAF" pada setiap frame.
Suara: mesolitica/malaysian-parler-tts-mini-v1 melalui tts_parler.py (Whisper pilih percubaan terbaik).
Jalankan:  PARLER_PY=<python dengan parler-tts> python3 build.py   ->  renders/kipas-jet-pejuang.mp4
"""
import json, math, os, random, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS, SR = 1080, 1920, 30, 44100
TMP = os.path.join(HERE, ".build")
OUT = os.path.join(HERE, "renders", "kipas-jet-pejuang.mp4")
FONT_B = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
FONT_M = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
os.makedirs(TMP, exist_ok=True)
os.makedirs(os.path.dirname(OUT), exist_ok=True)

# ---------------------------------------------------------------- watak & suara
VOICE = {  # penutur Parler, pic (faktor kadar sampel), tempo, warna tag
    "ZACK": dict(speaker="Husein", pitch=0.95, tempo=1.08, color=(40, 110, 220)),
    "MIRA": dict(speaker="Shafiqah Idayu", pitch=1.07, tempo=1.12, color=(200, 80, 170)),
    "MAK":  dict(speaker="Shafiqah Idayu", pitch=0.86, tempo=1.0, color=(220, 120, 20)),
}

# (watak, sari kata, teks untuk TTS)
L = lambda who, cap, say=None: dict(who=who, cap=cap, say=say or cap)

SCENES = [
    dict(name="hook", img="s3_blast", motion="shake", pre=0.2, post=0.0, sfx=[(0.0, "wind", 2.6)],
         title="POV: Panas KL tahap tak boleh blah",
         lines=[L("MIRA", "WEH STOP STOP STOP, MUKA AKU NAK TERCABUT!!",
                  "Weh, stop, stop, stop! Muka aku nak tercabut!")]),
    dict(name="rewind", img="s3_blast", motion="rewind", pre=1.3, post=0.0, sfx=[(0.0, "rewind", 1.2)],
         title="2 minit sebelum tu...", lines=[]),
    dict(name="s1", img="s1_mira", motion="zoom_in", pre=0.3, post=0.2, heat=True,
         lines=[L("MIRA", "Bang... panas gila weh. Aku rasa aku dah nampak cahaya dah ni...",
                  "Bang... panas gila weh. Aku rasa, aku dah nampak cahaya dah ni."),
                L("MIRA", "Kalau aku mati, cakap kat Mak aku sayang dia... tapi aircond tu aku punya.",
                  "Kalau aku mati, cakap kat mak aku sayang dia. Tapi aircond tu aku punya.")]),
    dict(name="s2", img="s2_zack", motion="punch", pre=0.5, post=0.2, sfx=[(0.0, "swoosh", 0.8)],
         lines=[L("ZACK", "Relek ah dik. Tepi. Biar profesional handle.",
                  "Relek lah dik. Tepi sikit. Biar profesional handle."),
                L("MIRA", "Benda kecik ni? Bro, aku nak angin, bukan nak bersin.",
                  "Benda kecik ni? Bro, aku nak angin, bukan nak bersin."),
                L("ZACK", "Kau tak kenal dia lagi, beb.", "Kau tak kenal dia lagi, beb.")]),
    dict(name="s3", img="s3_blast", motion="shake", pre=1.6, post=0.3, counter=1.5,
         sfx=[(0.0, "jet", 1.6), (1.5, "wind", 2.5)],
         lines=[L("MIRA", "WEH STOP STOP STOP!!", "Weh, stop, stop, stop!"),
                L("MIRA", "...Bro. Benda ni power gila. Tak boleh blah.",
                  "Bro. Benda ni power gila. Tak boleh blah.")]),
    dict(name="s4a", img="s4a_mak_marah", motion="punch", pre=0.3, post=0.2, sfx=[(0.0, "bonk", 0.4)],
         lines=[L("MAK", "Haaa! Bising apa ni?! Bil api bulan ni RM600!",
                  "Haaa! Bising apa ni? Bil api bulan ni, enam ratus ringgit!"),
                L("MAK", "Siapa buka aircond 24 jam, haa?!", "Siapa buka aircond dua puluh empat jam, haa?"),
                L("ZACK", "Mak, Mak, relek... cuba ni dulu.", "Mak, mak, relek. Cuba ni dulu.")]),
    dict(name="s4b", img="s4b_mak_bahagia", motion="zoom_in", pre=0.8, post=0.4, glow=True,
         sfx=[(0.0, "wind", 1.2), (0.2, "angel", 3.5)],
         lines=[L("MAK", "...Ya Allah. Sejuknya macam duduk atas Genting.",
                  "Ya Allah. Sejuknya, macam duduk atas Genting.")]),
    dict(name="s5", img="s5_product", motion="product", pre=0.4, post=0.4,
         lines=[L("ZACK", "Ni GOOJODOQ GFS017, bro. 17,700 RPM.",
                  "Ni Goojodoq, G F S zero one seven, bro. Tujuh belas ribu tujuh ratus RPM."),
                L("ZACK", "100 tahap kelajuan. Nak sepoi-sepoi ke nak taufan, kau pilih.",
                  "Seratus tahap kelajuan. Nak sepoi sepoi, ke nak taufan, kau pilih."),
                L("ZACK", "Tahan sampai 8.5 jam, cas guna Type-C je.",
                  "Tahan sampai lapan setengah jam. Cas guna Type C je."),
                L("ZACK", "Kecik, masuk poket... tapi angin dia, ganas.",
                  "Kecik, masuk poket. Tapi angin dia, ganas.")]),
    dict(name="s6", img="s6_ending", motion="zoom_in", pre=0.3, post=1.5, cta=True,
         sfx=[("end", "ding", 1.0)],
         lines=[L("MIRA", "Bang... tu kipas kau kan?", "Bang. Tu kipas kau kan?"),
                L("ZACK", "Tadi. Sekarang dah jadi harta pusaka.", "Tadi. Sekarang, dah jadi harta pusaka."),
                L("MAK", "Kau orang nak, beli sendiri. Ni Mak punya.", "Kau orang nak, beli sendiri. Ni mak punya."),
                L("ZACK+MIRA", "LINK KAT BEG KUNING, CEPAT!", "Link kat beg kuning, cepat!")]),
]

SPECS = [("17,700 RPM", "motor laju tinggi"), ("100 tahap", "kelajuan"),
         ("Sehingga 8.5 jam", "bateri"), ("Cas Type-C", "port USB-C")]

# ---------------------------------------------------------------- TTS
PARLER_PY = os.environ.get("PARLER_PY", sys.executable)

def tts_all():
    """Suara Parler Malaysia (lihat tts_parler.py), cache dalam .build/parler/."""
    rawdir = os.path.join(TMP, "parler"); os.makedirs(rawdir, exist_ok=True)
    jobs = []
    for sc in SCENES:
        for i, ln in enumerate(sc["lines"]):
            for who in ln["who"].split("+"):
                raw = os.path.join(rawdir, f"{sc['name']}_{i}_{who}.wav")
                if not os.path.exists(raw):
                    jobs.append(dict(out=raw, speaker=VOICE[who]["speaker"], text=ln["say"]))
    if jobs:
        jp = os.path.join(TMP, "jobs.json"); json.dump(jobs, open(jp, "w"), ensure_ascii=False)
        subprocess.run([PARLER_PY, os.path.join(HERE, "tts_parler.py"), jp], check=True)
    for sc in SCENES:
        for i, ln in enumerate(sc["lines"]):
            parts = []
            for who in ln["who"].split("+"):
                v = VOICE[who]
                raw = os.path.join(rawdir, f"{sc['name']}_{i}_{who}.wav")
                shp = os.path.join(TMP, f"{sc['name']}_{i}_{who}.wav")
                trim = ("silenceremove=start_periods=1:start_threshold=-42dB,areverse,"
                        "silenceremove=start_periods=1:start_threshold=-42dB,areverse")
                af = (f"{trim},asetrate={int(44100 * v['pitch'])},aresample={SR},"
                      f"atempo={v['tempo'] / v['pitch']:.4f},"
                      "highpass=f=80,acompressor=threshold=-18dB:ratio=3,loudnorm=I=-16:TP=-1.5")
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af", af, "-ar", str(SR),
                                "-ac", "1", shp], check=True)
                parts.append(read_wav(shp))
            m = max(len(p) for p in parts)
            mix = sum(np.pad(p, (0, m - len(p))) for p in parts) / (1 if len(parts) == 1 else 1.3)
            ln["audio"] = mix
            ln["dur"] = len(mix) / SR


def write_wav(path, y, sr):
    y = np.clip(y, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((y * 32767).astype(np.int16).tobytes())


def read_wav(path):
    with wave.open(path) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32767

# ---------------------------------------------------------------- timeline
GAP = 0.14

def layout():
    t = 0.0
    for sc in SCENES:
        sc["start"] = t
        cur = t + sc["pre"]
        for ln in sc["lines"]:
            ln["t0"], ln["t1"] = cur, cur + ln["dur"]
            cur = ln["t1"] + GAP
        sc["end"] = (cur - (GAP if sc["lines"] else 0)) + sc["post"]
        t = sc["end"]
    return t

# ---------------------------------------------------------------- SFX & muzik
rng = np.random.default_rng(7)

def env(n, a=0.02, r=0.3):
    e = np.ones(n); ai, ri = int(a * SR), int(r * SR)
    e[:ai] = np.linspace(0, 1, ai) if ai else 1
    if ri: e[-ri:] *= np.linspace(1, 0, ri)
    return e

def lowpass(x, k):
    k = max(1, int(k)); return np.convolve(x, np.ones(k) / k, mode="same")

def sfx(kind, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    if kind in ("wind", "swoosh"):
        x = lowpass(rng.standard_normal(n), 6 if kind == "wind" else 4)
        mod = 0.6 + 0.4 * np.sin(2 * np.pi * (1.3 if kind == "wind" else 0.6) * t)
        return x * mod * env(n, 0.15, 0.6) * (0.35 if kind == "wind" else 0.5)
    if kind == "jet":
        f = 120 + 900 * (t / dur) ** 2
        tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.25
        return (tone + lowpass(rng.standard_normal(n), 3) * 0.25 * (t / dur)) * env(n, 0.05, 0.1)
    if kind == "rewind":
        f = 900 - 600 * np.abs(np.sin(2 * np.pi * 3 * t))
        return np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.12 * env(n, 0.02, 0.2)
    if kind == "bonk":
        f = 220 * np.exp(-6 * t)
        return np.sin(2 * np.pi * np.cumsum(f + 90) / SR) * np.exp(-9 * t) * 0.8
    if kind == "ding":
        return (np.sin(2 * np.pi * 1320 * t) + 0.5 * np.sin(2 * np.pi * 1980 * t)) * np.exp(-4 * t) * 0.35
    if kind == "angel":
        x = sum(np.sin(2 * np.pi * f * t) for f in (523.25, 659.25, 783.99, 1046.5)) / 4
        return x * (0.5 + 0.5 * np.sin(2 * np.pi * 5 * t) * 0.2) * env(n, 0.6, 1.2) * 0.22
    return np.zeros(n)

def music(total):
    """Gelung ukulele ringkas (pluck) — ceria, perlahan di bawah dialog."""
    n = int(total * SR); out = np.zeros(n)
    bpm = 112; beat = 60 / bpm
    prog = [(261.63, 329.63, 392.0), (220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (196.0, 246.94, 293.66)]
    k, step = 0, 0
    while True:
        t0 = step * beat / 2
        if t0 >= total: break
        chord = prog[(step // 8) % 4]
        f = chord[[0, 1, 2, 1, 0, 2, 1, 2][step % 8]] * (2 if step % 4 == 3 else 1)
        m = int(0.6 * SR); tt = np.arange(m) / SR
        note = (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt)) * np.exp(-6 * tt)
        s = int(t0 * SR); e = min(n, s + m); out[s:e] += note[:e - s] * 0.09
        if step % 4 == 0:  # bass
            fb = chord[0] / 2; nb = (np.sin(2 * np.pi * fb * tt) * np.exp(-4 * tt))
            out[s:e] += nb[:e - s] * 0.08
        step += 1
    return out

def build_audio(total):
    n = int(total * SR) + SR
    mix = np.zeros(n)
    mus = music(total)
    duck = np.ones(len(mus))
    for sc in SCENES:
        if sc["name"] in ("rewind", "s3", "s4b"):  # senyap/berubah untuk impak
            a, b = int(sc["start"] * SR), int(sc["end"] * SR); duck[a:b] *= 0.15
        for ln in sc["lines"]:
            s = int(ln["t0"] * SR); mix[s:s + len(ln["audio"])] += ln["audio"] * 0.95
            a, b = int(ln["t0"] * SR), int(ln["t1"] * SR); duck[a:b] = np.minimum(duck[a:b], 0.45)
        for at, kind, d in sc.get("sfx", []):
            t0 = sc["end"] - 1.6 if at == "end" else sc["start"] + at
            x = sfx(kind, d); s = int(t0 * SR); mix[s:s + len(x)] += x[:max(0, n - s)]
    duck = lowpass(duck, int(0.08 * SR))
    mix[:len(mus)] += mus * duck
    mix /= max(1.0, np.abs(mix).max() / 0.95)
    path = os.path.join(TMP, "mix.wav"); write_wav(path, mix, SR)
    return path

# ---------------------------------------------------------------- visual
def font(sz, bold=True): return ImageFont.truetype(FONT_B if bold else FONT_M, sz)

DRAFT = False

def load_img(name):
    global DRAFT
    p = os.path.join(HERE, "scenes", name + ".png")
    if not os.path.exists(p):
        p = os.path.join(HERE, "thumbs", name + ".png"); DRAFT = True
        im = Image.open(p).convert("RGB")
        return im.resize((im.width * 10, im.height * 10), Image.BICUBIC).filter(ImageFilter.GaussianBlur(4))
    return Image.open(p).convert("RGB")

def cover(im, scale=1.0):
    s = max(W / im.width, H / im.height) * scale
    return im.resize((int(im.width * s + 0.5), int(im.height * s + 0.5)), Image.LANCZOS)

def wrap(draw, text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        nxt = (cur + " " + w_).strip()
        if draw.textlength(nxt, font=f) <= maxw: cur = nxt
        else: lines.append(cur); cur = w_
    if cur: lines.append(cur)
    return lines

def caption_layer(who, text):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    f = font(62); lines = wrap(d, text, f, W - 140)
    lh = 76; y0 = H - 470 - lh * (len(lines) - 1)
    # tag nama
    tf = font(40); tag = who.replace("+", " & ")
    tw = d.textlength(tag, font=tf)
    col = VOICE.get(who.split("+")[0], VOICE["ZACK"])["color"]
    d.rounded_rectangle((70, y0 - 78, 70 + tw + 44, y0 - 18), 18, fill=col + (255,))
    d.text((92, y0 - 74), tag, font=tf, fill="white")
    for i, ln in enumerate(lines):
        d.text((70, y0 + i * lh), ln, font=f, fill="white", stroke_width=7, stroke_fill="black")
    return lay

def title_layer(text, y=170, size=64, fill=(255, 220, 0)):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    f = font(size); lines = wrap(d, text, f, W - 120)
    for i, ln in enumerate(lines):
        tw = d.textlength(ln, font=f)
        d.text(((W - tw) / 2, y + i * (size + 14)), ln, font=f, fill=fill, stroke_width=8, stroke_fill="black")
    return lay

def ease(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)

def frame_bg(sc, base, lt, dur):
    """Kamera: zoom/pan/goncang ikut jenis gerakan."""
    m = sc["motion"]; p = lt / max(dur, 1e-6)
    z, dx, dy = 1.0, 0, 0
    if m == "zoom_in": z = 1.04 + 0.10 * p
    elif m == "punch": z = 1.05 + 0.18 * (1 - ease(lt / 0.35)) + 0.04 * p
    elif m in ("shake", "rewind"):
        z = 1.12; amp = 26 if m == "shake" else 0
        if sc.get("counter") and lt < sc["counter"]: amp = 6 + 10 * lt / sc["counter"]
        r = random.Random(int(lt * FPS)); dx, dy = r.uniform(-amp, amp), r.uniform(-amp, amp)
    src = base["src"]
    s = max(W / src.width, H / src.height) * z          # skala sumber -> skrin
    cw, ch = W / s, H / s                               # saiz potongan dalam piksel sumber
    x = (src.width - cw) / 2 + dx / s; y = (src.height - ch) / 2 + dy / s
    x = min(max(0, x), src.width - cw); y = min(max(0, y), src.height - ch)
    return src.transform((W, H), Image.EXTENT, (x, y, x + cw, y + ch), Image.BILINEAR)

def product_frame(lt, sc, prod):
    bg = Image.new("RGB", (W, H)); d = ImageDraw.Draw(bg)
    for yy in range(0, H, 8):  # gradien
        c = int(30 + 40 * yy / H); d.rectangle((0, yy, W, yy + 8), fill=(c, c + 18, c + 50))
    for k in range(9):  # garis angin
        yy = (k * 233 + int(lt * 900)) % H; d.line((0, yy, W, yy - 60), fill=(90, 140, 220), width=3)
    pw = 520; ph = int(prod.height * pw / prod.width)
    p = prod.resize((pw, ph), Image.LANCZOS)
    bob = int(18 * math.sin(lt * 2.2))
    mask = Image.new("L", p.size, 0); ImageDraw.Draw(mask).rounded_rectangle((0, 0, pw, ph), 60, fill=255)
    bg.paste(p, ((W - pw) // 2, 240 + bob), mask)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
    f1, f2 = font(70), font(38, False)
    dl.text((W / 2 - dl.textlength("GOOJODOQ GFS017", font=font(60)) / 2, 140), "GOOJODOQ GFS017",
            font=font(60), fill="white", stroke_width=5, stroke_fill="black")
    # kad spesifikasi muncul ikut baris VO
    times = [ln["t0"] - sc["start"] for ln in sc["lines"]]
    for i, (a, b) in enumerate(SPECS):
        show = [times[0] + 1.5, times[1], times[2], times[2] + 1.2][i]
        e = ease((lt - show) / 0.35)
        if e <= 0: continue
        cx = 70 + (i % 2) * 480; cy = 840 + (i // 2) * 195
        off = int((1 - e) * 300) * (-1 if i % 2 == 0 else 1)
        dl.rounded_rectangle((cx + off, cy, cx + off + 460, cy + 170), 28, fill=(255, 210, 0, 240))
        dl.text((cx + off + 26, cy + 22), a, font=font(54 if len(a) < 12 else 44), fill=(20, 20, 20))
        dl.text((cx + off + 26, cy + 106), b, font=f2, fill=(60, 60, 60))
    return bg, lay

def stamp_draft(img):
    d = ImageDraw.Draw(img)
    d.text((W - 300, 40), "DRAF", font=font(80), fill=(255, 40, 40), stroke_width=4, stroke_fill="white")

def render(total, audio):
    random.seed(3)
    imgs = {}
    for sc in SCENES:
        if sc["img"] not in imgs:
            src = load_img(sc["img"]); imgs[sc["img"]] = {"src": src}
    prod = imgs["s5_product"]["src"]
    caps = {}
    for sc in SCENES:
        for ln in sc["lines"]:
            caps[id(ln)] = caption_layer(ln["who"], ln["cap"])
        if sc.get("title"): sc["_title"] = title_layer(sc["title"], y=200 if sc["name"] == "hook" else 820, size=70 if sc["name"] == "hook" else 90)
    cta = title_layer("TEKAN BEG KUNING sebelum Mak rampas yang last!", y=230, size=66)
    vid = os.path.join(TMP, "video.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", audio,
                           "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
                           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", OUT],
                          stdin=subprocess.PIPE)
    nf = int(total * FPS)
    for fi in range(nf):
        t = fi / FPS
        sc = next(s for s in SCENES if s["start"] <= t < s["end"] or s is SCENES[-1])
        lt = t - sc["start"]; dur = sc["end"] - sc["start"]
        if sc["motion"] == "product":
            img, lay = product_frame(lt, sc, prod); img = img.convert("RGBA"); img.alpha_composite(lay)
        else:
            img = frame_bg(sc, imgs[sc["img"]], lt, dur)
            if sc["motion"] == "rewind":
                img = ImageOps.grayscale(img).convert("RGB")
                d = ImageDraw.Draw(img)
                for yy in range(int(t * 600) % 40, H, 40): d.line((0, yy, W, yy), fill=(40, 40, 40), width=3)
            if sc.get("heat"):
                img = Image.blend(img, Image.new("RGB", (W, H), (255, 150, 40)), 0.12)
            if sc.get("glow"):
                img = Image.blend(img, Image.new("RGB", (W, H), (255, 245, 210)), 0.10 + 0.08 * math.sin(lt * 3))
            img = img.convert("RGBA")
        if sc.get("counter") and lt < sc["counter"] + 0.6:  # skrin LED naik 1 -> 100
            v = 1 + int(99 * ease(lt / sc["counter"]))
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
            d.ellipse((W / 2 - 230, 520, W / 2 + 230, 980), fill=(10, 10, 14, 235), outline=(200, 200, 210), width=14)
            s = str(v); f = font(200)
            d.text((W / 2 - d.textlength(s, font=f) / 2, 630), s, font=f, fill=(120, 230, 255))
            img.alpha_composite(lay)
        if sc.get("_title") is not None and (sc["name"] != "hook" or lt < 2.4):
            img.alpha_composite(sc["_title"])
        if sc.get("cta") and lt > sc["lines"][-1]["t0"] - sc["start"]:
            img.alpha_composite(cta)
        for ln in sc["lines"]:
            if ln["t0"] - 0.05 <= t < ln["t1"] + 0.15:
                img.alpha_composite(caps[id(ln)])
        # fade antara babak
        fade = min(1, lt / 0.12, (dur - lt) / 0.12)
        out = img.convert("RGB")
        if fade < 1 and sc["name"] not in ("hook",):
            out = Image.blend(Image.new("RGB", (W, H)), out, max(0, fade))
        if DRAFT: stamp_draft(out)
        ff.stdin.write(out.tobytes())
        if fi % 150 == 0: print(f"  frame {fi}/{nf}", flush=True)
    ff.stdin.close(); ff.wait()

if __name__ == "__main__":
    print("TTS..."); tts_all()
    total = layout(); print(f"Tempoh: {total:.1f}s")
    for sc in SCENES: print(f"  {sc['name']:7s} {sc['start']:5.1f} -> {sc['end']:5.1f}")
    print("Audio..."); audio = build_audio(total)
    print("Render..."); render(total, audio)
    print("Siap:", OUT, "(DRAF)" if DRAFT else "")
