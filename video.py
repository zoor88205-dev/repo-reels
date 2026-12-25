"""Draws the reel: parcel-box style, no characters. Look changes every day."""
from __future__ import annotations

import base64
import datetime as dt
import math
import os
import subprocess
import sys
import textwrap
import time
import wave
from pathlib import Path

import httpx
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 720, 1280, 30
OUT = Path("output")
INK, WHITE, RED, GRN, CREAM = (18, 22, 28), (255, 255, 255), (235, 68, 68), (46, 190, 110), (246, 240, 225)
# background, glow, accent, box
THEMES = [((8, 28, 32), (34, 96, 98), (255, 214, 54), (196, 154, 98)),
          ((24, 12, 40), (92, 52, 140), (120, 240, 170), (88, 76, 150)),
          ((36, 12, 12), (140, 52, 40), (255, 190, 60), (190, 120, 90)),
          ((8, 16, 40), (40, 72, 150), (90, 220, 255), (70, 100, 150)),
          ((10, 30, 16), (48, 110, 64), (255, 150, 120), (170, 150, 100))]
YEL, KRAFT, BG = THEMES[0][2], THEMES[0][3], None
F: dict = {}


def font(s, k="b"):
    name = {"b": "poppins/Poppins-Bold.ttf", "r": "poppins/Poppins-Regular.ttf",
            "a": "anton/Anton-Regular.ttf"}[k]
    path = OUT / "fonts" / name.split("/")[1]
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        r = httpx.get("https://raw.githubusercontent.com/google/fonts/main/ofl/" + name, timeout=60)
        r.raise_for_status()
        path.write_bytes(r.content)
    return F.setdefault((s, k), ImageFont.truetype(str(path), s))


def clamp(x): return min(max(x,0),1)
def ease(x): return 1-(1-clamp(x))**3
def pop(x): x=clamp(x); return 1+2.7*(x-1)**3+1.7*(x-1)**2
def T(d,xy,s,z,c=WHITE,k="b",a="mm"): d.text(xy,s,font=font(z,k),fill=c,anchor=a)
def put(base,im,cx,cy,s=1,ang=0,shadow=True):
    if s<.05: return
    im=im.resize((max(1,int(im.width*s)),max(1,int(im.height*s))),Image.BICUBIC)
    if ang: im=im.rotate(ang,expand=True,resample=Image.BICUBIC)
    x,y=int(cx-im.width/2),int(cy-im.height/2)
    if shadow:
        a=im.getchannel("A").point(lambda v:int(v*.45))
        sh=Image.new("RGBA",(im.width+60,im.height+60),(0,0,0,0)); sh.paste((0,0,0,255),(30,30),a)
        sh=sh.filter(ImageFilter.GaussianBlur(14)); base.paste(sh,(x-30,y-6),sh)
    base.paste(im,(x,y),im)
def panel(w,h,fill,r=24,out=None):
    im=Image.new("RGBA",(w,h),(0,0,0,0)); d=ImageDraw.Draw(im)
    d.rounded_rectangle([0,0,w-1,h-1],r,fill=fill,outline=out,width=4); return im,d
def sticker(text,z,fill,col=INK):
    w=int(font(z,"a").getlength(text))+56; im,d=panel(w,z+46,fill,14); T(d,(w/2,(z+46)/2),text,z,col,"a"); return im
def doc(label,color,w=250,h=320):
    im,d=panel(w,h,CREAM,18)
    d.rounded_rectangle([20,22,w-20,92],10,fill=color); T(d,(w/2,57),label,38,WHITE,"a")
    for i in range(6): d.rounded_rectangle([24,120+i*30,w-24-(i%3)*40,132+i*30],6,fill=(190,184,170))
    return im
def caption(im,s,t,dur):
    w=s.split(); i=min(int(t/(dur*.8)*len(w)),len(w)-1); st=i//3*3; ch=w[st:st+3]
    d=ImageDraw.Draw(im); f=font(40); x=(W-d.textlength(" ".join(ch),font=f))/2
    d.rounded_rectangle([x-22,1052,W-x+22,1128],14,fill=(10,12,16))
    for k,word in enumerate(ch):
        l=d.textlength(word,font=f)
        if st+k==i: d.rounded_rectangle([x-8,1062,x+l+8,1118],10,fill=YEL)
        T(d,(x,1090),word,40,INK if st+k==i else WHITE,"b","lm"); x+=l+d.textlength(" ",font=f)


def clean(s):
    return "".join(c for c in str(s) if ord(c) < 256).strip()


def fit(text, z, fill, col=INK):
    while z > 30 and font(z, "a").getlength(text) > 600:
        z -= 4
    return sticker(text, z, fill, col)


def box(name):
    im, d = panel(520, 330, KRAFT, 16, (60, 40, 24))
    d.rectangle([228, 0, 292, 330], fill=tuple(min(v + 25, 255) for v in KRAFT))
    d.rectangle([60, 26, 460, 62], fill=(40, 28, 18))
    label, dl = panel(420, 170, CREAM, 10)
    owner, repo = name.split("/", 1)
    T(dl, (210, 34), "GITHUB REPO", 22, (120, 110, 100))
    for y, text, z in ((80, owner + "/", 28), (128, repo, 40)):
        while z > 16 and font(z).getlength(text) > 390:
            z -= 2
        T(dl, (210, y), text, z, INK)
    im.paste(label, (50, 110), label)
    return im


def cards(im, lines, t, dot, y=470):
    for i, line in enumerate(lines):
        if t > .35 + i * .5:
            p, d = panel(620, 120, CREAM, 20)
            d.ellipse([28, 40, 68, 80], fill=dot)
            z = 34
            while z > 20 and font(z).getlength(line) > 500:
                z -= 2
            T(d, (92, 60), line, z, INK, "b", "lm")
            put(im, p, 360 + (600 if i % 2 == 0 else -600) * (1 - ease((t - .35 - i * .5) / .35)), y + i * 165)


def scenes(s, f):
    def hook(im, t):
        put(im, fit(clean(s["hook_top"]).upper(), 100, WHITE), 360, 240, pop(t / .3), -3)
        put(im, fit(clean(s["hook_bottom"]).upper(), 100, YEL), 360, 390, pop((t - .2) / .3), 2)
        put(im, box(f["name"]), 360, 760, pop((t - .1) / .4), 6 * math.sin(t * 7) * math.exp(-t))

    def problem(im, t):
        put(im, fit(clean(s["problem_title"]).upper(), 72, WHITE), 360, 270, pop(t / .3), -2)
        cards(im, [clean(x) for x in s["problems"]], t, RED)

    def reveal(im, t):
        put(im, fit("OPEN THE BOX", 80, YEL), 360, 250, pop(t / .3), 2)
        for i, label in enumerate([f"{f['stars']:,} STARS", f["license"] + " LICENSE", f["language"].upper()]):
            if label and t > .7 + i * .4:
                u = ease((t - .7 - i * .4) / .5)
                put(im, fit(label, 46, CREAM), 360 + (i - 1) * 90 * u, 700 - (290 - i * 100) * u, u, (i - 1) * 7)
        put(im, box(f["name"]), 360, 880, pop(t / .35))

    def does(im, t):
        put(im, fit("WHAT IT DOES", 80, WHITE), 360, 270, pop(t / .3), 2)
        cards(im, [clean(x) for x in s["points"]], t, GRN)

    def start(im, t):
        command = clean(s.get("command", ""))
        put(im, fit("RUN THIS" if command else "GET IT ON GITHUB", 80, YEL), 360, 260, pop(t / .3), -2)
        p, d = panel(640, 400, INK, 24, (80, 90, 100))
        for i, c in enumerate([RED, (255, 214, 54), GRN]):
            d.ellipse([28 + i * 36, 24, 50 + i * 36, 46], fill=c)
        text = "$ " + command if command else "github.com/" + f["name"]
        for i, line in enumerate(textwrap.wrap(text, 32)[:4]):
            T(d, (36, 140 + i * 60), line[:max(0, int(t * 32) - i * 32)], 30, GRN, "r", "lm")
        put(im, p, 360, 650, .85 + .15 * pop(t / .35))

    def catch(im, t):
        put(im, fit("THE CATCH?", 90, WHITE), 360, 270, pop(t / .3), 3)
        cards(im, ["Free and open source", clean(s["catch"])], t, YEL, 560)

    def save(im, t):
        put(im, fit("SAVE THIS", 120, YEL), 360, 360, pop(t / .3) * (1 + .03 * math.sin(t * 9)), -3)
        put(im, box(f["name"]), 360, 680, pop((t - .2) / .4), 3 * math.sin(t * 2))
        put(im, fit("FOLLOW FOR MORE FREE REPOS", 40, WHITE), 360, 960, pop((t - .6) / .35))

    voice = [clean(x) for x in s["voice"]]
    order = [hook, problem, reveal, does, start, catch]
    if dt.date.today().toordinal() % 3 == 0:  # some days show the repo before the problem
        order[1], order[2] = order[2], order[1]
        voice[1], voice[2] = voice[2], voice[1]
    return list(zip(order, voice)) + [(save, "Save this and follow for more.")]


def speak(text, path):
    """Gemini voice. Returns False if the service is unavailable."""
    body = {"contents": [{"role": "user", "parts": [
        {"text": text, "speech_metadata": {"style": "high energy, curious, fast paced"}}]}],
        "generationConfig": {"responseModalities": ["AUDIO"],
                             "speechConfig": {"voiceConfig": {"voice": "Fenrir"}}}}
    for wait in (35, 65, 0):
        try:
            r = httpx.post("https://generativelanguage.googleapis.com/v1beta/models/"
                           "gemini-3.8-flash-tts:generateContent", json=body, timeout=180,
                           headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
            if r.status_code == 200:
                data = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]
                path.write_bytes(base64.b64decode(data))
                return True
            print("voice HTTP", r.status_code, flush=True)
            if r.status_code not in (429, 500, 503):
                break
        except Exception as e:  # noqa: BLE001 - timeout or unexpected reply
            print("voice attempt failed:", type(e).__name__, flush=True)
        time.sleep(wait)
    return False


def backup_voice(text, path):
    name = "en_US-ryan-medium"
    model = OUT / "voices" / f"{name}.onnx"
    if not model.exists():
        model.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([sys.executable, "-m", "piper.download_voices", name,
                        "--data-dir", str(model.parent)], check=True)
    subprocess.run([sys.executable, "-m", "piper", "-m", str(model), "-f", str(path)],
                   input=text.encode(), check=True)


def seconds_of(path):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                                          "format=duration", "-of", "csv=p=0", str(path)]))


def sound_effects(cuts, total):
    sr = 44100
    audio = np.zeros(int(total * sr) + sr)
    rng = np.random.default_rng(1)
    for start in cuts:
        n, i = int(.28 * sr), int(start * sr)
        noise = np.convolve(rng.standard_normal(n), np.ones(12) / 12, "same")
        audio[i:i + n] += noise * np.sin(np.linspace(0, np.pi, n)) ** 2 * .5
        m, j = int(.09 * sr), i + n
        x = np.arange(m) / sr
        audio[j:j + m] += np.sin(2 * np.pi * (520 - 1800 * x) * x) * np.exp(-x * 40) * .25
    with wave.open(str(OUT / "sfx.wav"), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())


def render(s: dict, facts: dict) -> Path:
    global YEL, KRAFT, BG
    OUT.mkdir(exist_ok=True)
    dark, glow, YEL, KRAFT = THEMES[dt.date.today().toordinal() % len(THEMES)]
    base = Image.new("RGB", (W, H), dark)
    ImageDraw.Draw(base).ellipse([-60, 230, 780, 1050], fill=glow)
    BG = base.filter(ImageFilter.GaussianBlur(140))
    parts = scenes(s, facts)

    paths = [OUT / f"voice{i}.wav" for i in range(len(parts))]
    if not all(speak(line, p) for (_, line), p in zip(parts, paths)):
        for (_, line), p in zip(parts, paths):  # one voice for the whole video
            backup_voice(line, p)
    frames = [int(max(seconds_of(p) + .25, 2.6) * FPS) for p in paths]
    total = sum(frames) / FPS
    cuts = [sum(frames[:i]) / FPS for i in range(len(frames))]
    sound_effects(cuts, total)

    inputs, chains = ["-i", str(OUT / "sfx.wav")], ""
    for i, (p, n) in enumerate(zip(paths, frames)):
        inputs += ["-i", str(p)]
        chains += f"[{i + 2}:a]aresample=44100,apad,atrim=0:{n / FPS:.4f}[a{i}];"
    chains += "".join(f"[a{i}]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1[v];"
    chains += "[v][1:a]amix=inputs=2:duration=first:normalize=0[mix]"
    video = OUT / "reel.mp4"
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", *inputs, "-filter_complex", chains, "-map", "0:v", "-map", "[mix]",
         "-vf", "scale=1080:1920", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
         "-shortest", str(video)], stdin=subprocess.PIPE)
    for (fn, line), n, start in zip(parts, frames, cuts):
        for k in range(n):
            t = k / FPS
            im = BG.copy()
            fn(im, t)
            caption(im, line, t, n / FPS)
            z = 1 + .035 * k / n + (.09 * (1 - t / .18) if t < .18 else 0)
            im = im.resize((int(W * z), int(H * z)), Image.BILINEAR)
            x, y = (im.width - W) // 2, (im.height - H) // 2
            im = im.crop((x, y, x + W, y + H))
            ImageDraw.Draw(im).rectangle([0, 0, W * (start + t) / total, 8], fill=YEL)
            proc.stdin.write(im.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    return video
