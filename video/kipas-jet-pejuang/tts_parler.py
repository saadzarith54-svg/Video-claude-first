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

TRIES, GOOD = 3, 0.85
NAME = "mesolitica/malaysian-parler-tts-mini-v1"

def norm(s):
    return re.sub(r"[^a-z ]", "", s.lower().replace("-", " ")).split()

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
