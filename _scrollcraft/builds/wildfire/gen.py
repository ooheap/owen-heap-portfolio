"""
Generate or edit an image with Google Gemini (AI Studio key from the repo .env).

    python gen.py still "<scene>" out/hero.png [--ar 16:9]
    python gen.py edit  "<instruction>" in.png out/plate.png [--ar 16:9]

Every 'still' prompt is PREAMBLE + blank line + scene, verbatim, so separately
generated images read as one shoot. The key is read from ../../../.env and is
never printed or written anywhere else.
"""

import base64
import os
import sys
import time

import requests

MODEL = "gemini-3-pro-image"
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
HERE = os.path.dirname(os.path.abspath(__file__))
ENV = os.path.join(HERE, "..", "..", "..", ".env")

PREAMBLE = (
    "Cinematic documentary photography of the American West, shot on 35mm "
    "anamorphic lenses. Low-key exposure, true blacks, matte film grain, high "
    "dynamic range, natural haze. One dominant warm light source (low sun or "
    "firelight), cool ambient fill, deep falloff into shadow. Colour grade of "
    "deep charcoal, ember orange and amber highlights, desaturated mid-tones, a "
    "trace of cold blue in the shadows. Photographic realism. NOT 3D render, NOT "
    "illustration, NOT CGI, no digital glow, no plastic sheen, no text, no "
    "lettering, no watermark, no people, no vehicles, no buildings."
)


def key() -> str:
    for line in open(ENV):
        if line.startswith("GEMINI_API_KEY="):
            return line.split("=", 1)[1].strip()
    sys.exit("GEMINI_API_KEY not found in .env")


def call(parts, ar, out):
    body = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
            "imageConfig": {"aspectRatio": ar, "imageSize": "2K"},
        },
    }
    for attempt in range(3):
        r = requests.post(URL, json=body, headers={"x-goog-api-key": key()}, timeout=300)
        if r.status_code == 200:
            break
        print(f"HTTP {r.status_code}: {r.text[:300]}", file=sys.stderr)
        time.sleep(5 * (attempt + 1))
    else:
        sys.exit(1)
    for cand in r.json().get("candidates", []):
        for p in cand.get("content", {}).get("parts", []):
            data = p.get("inlineData") or p.get("inline_data")
            if data:
                os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
                with open(out, "wb") as f:
                    f.write(base64.b64decode(data["data"]))
                print("saved", out)
                return
    sys.exit(f"no image returned: {r.text[:400]}")


def main():
    args = sys.argv[1:]
    ar = "16:9"
    if "--ar" in args:
        i = args.index("--ar"); ar = args[i + 1]; del args[i:i + 2]
    mode = args[0]
    if mode == "still":
        prompt, out = args[1], args[2]
        call([{"text": PREAMBLE + "\n\n" + prompt}], ar, out)
    elif mode == "edit":
        prompt, src, out = args[1], args[2], args[3]
        img = base64.b64encode(open(src, "rb").read()).decode()
        mime = "image/png" if src.endswith(".png") else "image/jpeg"
        call([{"inlineData": {"mimeType": mime, "data": img}}, {"text": prompt}], ar, out)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
