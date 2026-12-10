"""Uluru, a natural wonder: the great sandstone monolith in the red centre of Australia, long and low, its sides rising
steeply from the plain and rounding over to its top, fluted with gullies down which the rain runs (dark streaks where
it has), with caves undercut at its foot, standing on red sand with tufts of spinifex. Its outline after the real
rock's (about 3.6 km by 1.9 km, 348 m high), its height made up to read at map scale. Blender z up; its long side
faces -y (the export's +z, the front). Args after --: OUT.glb"""
import bpy, sys, math, os
import numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from natural import *
out = sys.argv[sys.argv.index('--') + 1]
reset()
H = 19.0
L, W = 37.0, 19.5  # half its length (along x) and width (along y)
mats = [texture('rock', (0.66, 0.30, 0.15), 0.10, 1), texture('rock_light', (0.74, 0.40, 0.20), 0.08, 2),
        texture('water_stain', (0.24, 0.17, 0.14), 0.12, 3), texture('red_sand', (0.72, 0.38, 0.20), 0.08, 4),
        texture('spinifex', (0.55, 0.52, 0.32), 0.10, 5), texture('cave', (0.20, 0.10, 0.07), 0.10, 6)]


def dist(x, y):
    # How far out a point is, 1 at the rock's foot: a rounded oblong, its north side a little straighter.
    a = np.arctan2(y, x)
    bulge = 1 + 0.05 * np.sin(2 * a + 0.4) + 0.03 * fbm(x, y, 3, (4, 8))
    return (np.abs(x / L) ** 2.6 + np.abs(y / W) ** 2.6) ** (1 / 2.6) / bulge


def flutes(x, y):
    a = np.arctan2(y / W, x / L)
    return np.sin(30 * a + 4.0 * fbm(x, y, 5, (4, 8, 16))) * (0.5 + 0.5 * noise(x, y, 9, 6))


def height(x, y):
    d = dist(x, y)
    rock = H * np.clip(1 - d ** 7, 0, 1) ** 0.45  # sheer sides rounding over to its top
    rock *= 1 + 0.06 * fbm(x, y, 7, (6, 12, 24))  # its top's swells
    rock -= 0.7 * np.clip(-flutes(x, y), 0, 1) * np.clip((d - 0.55) * 3, 0, 1) * (d < 1)  # gullies down its sides
    rock = np.where(d < 1, np.maximum(rock, 0.0), 0.0)
    sand = 0.4 * np.clip(1 - (d - 1.0) / 0.2, 0, 1) * (d >= 0.85)  # the sand drifted round its foot
    return np.maximum(rock, sand)


def paint(x, y, z, slope):
    d = dist(x, y)
    stain = (flutes(x, y) < -0.45) & (slope > 0.45) & (z > 2) & (z < H * 0.8 + 3 * fbm(x, y, 15, (8,)))
    k = np.where(fbm(x, y, 9, (6, 12)) > 0.15, 1, 0)
    k = np.where(stain, 2, k)
    k = np.where((z < 3.0) & (slope > 0.6) & (fbm(x, y, 11, (12, 24)) > 0.25), 5, k)  # caves at its foot
    ground = d > 0.99
    return np.where(ground, np.where(fbm(x, y, 13, (16, 32)) > 0.1, 4, 3), k)


surface('uluru', height, paint, mats, n=120)
join_all('uluru')
export(out)
