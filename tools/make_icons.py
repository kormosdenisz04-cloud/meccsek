#!/usr/bin/env python3
"""Focilabda ikonok rajzolása (numpy és Pillow kell hozzá)."""
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "docs" / "icons"
P = (1 + 5 ** 0.5) / 2
pent = np.array([v for a in (-1, 1) for b in (-P, P) for v in ((0, a, b), (a, b, 0), (b, 0, a))], float)
pent /= np.linalg.norm(pent, axis=1)[:, None]
q = 1 / P
hexa = np.array([(a, b, c) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]
                + [v for a in (-q, q) for b in (-P, P) for v in ((0, b, a), (b, a, 0), (a, 0, b))], float)
hexa /= np.linalg.norm(hexa, axis=1)[:, None]
# Forgatás, hogy egy ötszög nézzen szembe.
z = pent[0]
x = np.cross([0.3, 1, 0.2], z); x /= np.linalg.norm(x)
R = np.stack([x, np.cross(z, x), z])
pent, hexa = pent @ R.T, hexa @ R.T


def ball(size, radius):
    n = size * 4
    g = (np.arange(n) + .5) / n * 2 - 1
    X, Y = np.meshgrid(g, -g)
    X, Y = X / radius, Y / radius
    r2 = X ** 2 + Y ** 2
    pts = np.stack([X, Y, np.sqrt(np.clip(1 - r2, 0, 1))], -1)
    # Csonkolt ikozaéder lapsíkjai: ötszög 2.327, hatszög 2.267 távolságra.
    score = np.concatenate([pts @ pent.T / 2.327, pts @ hexa.T / 2.267], -1)
    top = np.sort(score, -1)
    black = (score.argmax(-1) < 12) | (top[..., -1] - top[..., -2] < .009)
    img = np.empty((n, n, 3), np.uint8); img[:] = (0, 101, 58)
    inside = r2 <= 1
    img[inside] = 255
    img[inside & (black | (r2 > .925))] = 0
    return Image.fromarray(img).resize((size, size), Image.LANCZOS)


OUT.mkdir(parents=True, exist_ok=True)
ball(192, .88).save(OUT / "icon-192.png")
ball(512, .88).save(OUT / "icon-512.png")
ball(512, .70).save(OUT / "icon-maskable-512.png")
