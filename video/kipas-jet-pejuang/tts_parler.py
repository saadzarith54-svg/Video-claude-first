"""Jana suara dengan mesolitica/malaysian-parler-tts-mini-v1 dan pilih percubaan terbaik.

Model ini rawak: kadang-kadang ayat tersasul. Setiap ayat dijana sehingga TRIES kali,
ditranskrip dengan Whisper, dan versi yang paling hampir dengan teks skrip disimpan.

Guna:  <python dengan parler-tts==0.2.3 + openai-whisper> tts_parler.py jobs.json
jobs.json: [{"out": "path.wav", "speaker": "Husein", "text": "..."}, ...]
"""
import difflib, json, re, sys
import soundfile as sf
import torch
import whisper
from parler_tts import ParlerTTSForConditionalGeneration
from transformers import AutoTokenizer

TRIES, GOOD = int(__import__("os").environ.get("TTS_TRIES", 3)), 0.85
NAME = "mesolitica/malaysian-parler-tts-mini-v1"

ONES = "kosong satu dua tiga empat lima enam tujuh lapan sembilan".split()

def malay_num(n):
    """Integer -> perkataan Melayu (cukup untuk angka dalam skrip)."""
    if n < 10: return ONES[n]
    if n < 20: return {10: "sepuluh", 11: "sebelas"}.get(n, ONES[n - 10] + " belas")
    if n < 100: return ONES[n // 10] + " puluh" + ("" if n % 10 == 0 else " " + ONES[n % 10])
    if n < 1000:
        h = "seratus" if n // 100 == 1 else ONES[n // 100] + " ratus"
        return h + ("" if n % 100 == 0 else " " + malay_num(n % 100))
    t = "seribu" if n // 1000 == 1 else malay_num(n // 1000) + " ribu"
    return t + ("" if n % 1000 == 0 else " " + malay_num(n % 1000))

def norm(s):
    s = s.lower().replace("-", " ")
    s = re.sub(r"(\d+)\.5", lambda m: malay_num(int(m.group(1))) + " setengah", s)
    s = re.sub(r"\d[\d,]*", lambda m: malay_num(int(m.group(0).replace(",", ""))), s)
    return re.sub(r"[^a-z ]", "", s).split()

def score(a, b):
    return difflib.SequenceMatcher(None, " ".join(norm(a)), " ".join(norm(b))).ratio()

def main(path):
    jobs = json.load(open(path))
    model = ParlerTTSForConditionalGeneration.from_pretrained(NAME)
    tok = AutoTokenizer.from_pretrained(NAME)
    asr = whisper.load_model("small")
    sr = model.config.sampling_rate
    for k, job in enumerate(jobs):
        best = (-1, None, "")
        for t in range(TRIES):
            torch.manual_seed(100 * k + t)
            d = tok(job["speaker"], return_tensors="pt"); p = tok(job["text"], return_tensors="pt")
            with torch.no_grad():
                g = model.generate(input_ids=d.input_ids, attention_mask=d.attention_mask,
                                   prompt_input_ids=p.input_ids, prompt_attention_mask=p.attention_mask)
            audio = g.cpu().numpy().squeeze()
            sf.write(job["out"], audio, sr)
            heard = asr.transcribe(job["out"], language="ms", fp16=False)["text"].strip()
            s = score(job["text"], heard)
            if s > best[0]: best = (s, audio, heard)
            if s >= GOOD: break
        sf.write(job["out"], best[1], sr)
        print(f"[{k + 1}/{len(jobs)}] {best[0]:.2f}  {job['speaker']}: {job['text']!r} -> {best[2]!r}", flush=True)

if __name__ == "__main__":
    main(sys.argv[1])
