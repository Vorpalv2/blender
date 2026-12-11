#!/usr/bin/env python3
"""Generate crisp, subtly weathered historical markings for Tiger I (Tank 131)."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'textures')
os.makedirs(OUT_DIR, exist_ok=True)


def add_chipping(img, seed=42, amount=0.06):
    """Subtle realistic paint chipping on decals."""
    rng = np.random.default_rng(seed)
    arr = np.asarray(img, np.float32)
    h, w = arr.shape[:2]
    # Low-res noise upscaled for organic paint chips
    n = rng.random((h // 8, w // 8))
    n_img = Image.fromarray((n * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR)
    mask = (np.asarray(n_img, np.float32) / 255.0) < amount
    arr[mask, 3] *= 0.15
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), 'RGBA')


def make_balkenkreuz():
    """WWII Wehrmacht Balkenkreuz (white L-brackets around black cross)."""
    s = 512
    im = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = s // 2
    arm = 185
    w_outer = 112
    w_inner = 72
    w_core = 44

    # White outer brackets (4 L-shapes around the cross)
    white = (232, 228, 218, 245)
    black = (24, 24, 26, 240)
    # Draw white cross
    d.rectangle([c - arm, c - w_outer // 2, c + arm, c + w_outer // 2], fill=white)
    d.rectangle([c - w_outer // 2, c - arm, c + w_outer // 2, c + arm], fill=white)
    # Cut out ends slightly so only L-corners + black core remain (classic outlined Balkenkreuz)
    d.rectangle([c - arm - 4, c - w_inner // 2, c + arm + 4, c + w_inner // 2], fill=black)
    d.rectangle([c - w_inner // 2, c - arm - 4, c + w_inner // 2, c + arm + 4], fill=black)
    # Trim the very outer tips of the white bars so it forms crisp brackets
    d.rectangle([c - arm, c - w_outer // 2, c - arm + 26, c + w_outer // 2], fill=(0, 0, 0, 0))
    d.rectangle([c + arm - 26, c - w_outer // 2, c + arm, c + w_outer // 2], fill=(0, 0, 0, 0))
    d.rectangle([c - w_outer // 2, c - arm, c + w_outer // 2, c - arm + 26], fill=(0, 0, 0, 0))
    d.rectangle([c - w_outer // 2, c + arm - 26, c + w_outer // 2, c + arm], fill=(0, 0, 0, 0))
    # Restore crisp inner black cross all the way out
    d.rectangle([c - arm + 26, c - w_core // 2, c + arm - 26, c + w_core // 2], fill=black)
    d.rectangle([c - w_core // 2, c - arm + 26, c + w_core // 2, c + arm - 26], fill=black)

    im = add_chipping(im, seed=11, amount=0.07)
    path = os.path.join(OUT_DIR, 'balkenkreuz.png')
    im.save(path)
    return path


def make_turret_number(num='131'):
    """Classic German white-outlined black tactical turret number (Tiger 131!)."""
    w, h = 768, 384
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    font_path = '/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf'
    if not os.path.exists(font_path):
        font_path = '/System/Library/Fonts/Supplemental/DIN Alternate Bold.ttf'
    f = ImageFont.truetype(font_path, 290)
    # Draw crisp white outline then dark charcoal fill
    cx, cy = w // 2, h // 2 + 12
    for ox in range(-12, 13, 3):
        for oy in range(-12, 13, 3):
            if ox * ox + oy * oy <= 144:
                d.text((cx + ox, cy + oy), num, font=f, fill=(235, 230, 218, 245), anchor='mm')
    d.text((cx, cy), num, font=f, fill=(28, 28, 30, 242), anchor='mm')
    im = add_chipping(im, seed=29, amount=0.06)
    path = os.path.join(OUT_DIR, 'turret_131.png')
    im.save(path)
    return path


if __name__ == '__main__':
    print('created:', make_balkenkreuz(), make_turret_number('131'))
