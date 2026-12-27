"""눈길 순록 추격 — 덩어리(블록아웃) 애니매틱. 크레딧 안 씀, 이 PC 에서 렌더.

  .venv/bin/python boards/2026-12-27-board/animatic.py            # animatic.mp4 (30초 · 1280x720 · 24fps)
  .venv/bin/python boards/2026-12-27-board/animatic.py --stills    # 장면별 대표 컷 PNG → blockout/ + 보드에 연결
  .venv/bin/python boards/2026-12-27-board/animatic.py --draft     # 640x360 빠른 확인

회색 덩어리(상자)만 쓴다: SUV · 순록 · 사냥꾼(머리 · 우샨카 · 몸 · 팔) · 나무 · 길.
장면 시간·카메라는 board.json 장면표와 맞춘다 (1 드론 → 2 범퍼 뒤 → 3 운전석 정면 → 4 POV → 5 측면 슬라이드 → 6 얼굴 → 7 설원).
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FPS = 24
DUR = 30.0

# ---------------------------------------------------------------- 수학
def norm(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else v


def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def lerp(a, b, t):
    return a + (b - a) * t


# ---------------------------------------------------------------- 길 (xz 평면, +z 앞, +x 오른쪽)
Z_TURN = 150.0      # 여기서 길이 오른쪽 설원으로 꺾인다
R_TURN = 22.0
SIDE_CAM = np.array([30.0, 2.4, 140.0])   # 5번 장면 카메라 (꺾이는 곳 안쪽 설원)


def path_point(s):
    """길 위 거리 s → (x, z, heading). heading 0 = +z, 양수 = 오른쪽."""
    if s <= Z_TURN:
        return 0.0, s, 0.0
    arc = (s - Z_TURN) / R_TURN
    max_arc = math.radians(70)
    if arc <= max_arc:
        x = R_TURN * (1 - math.cos(arc))
        z = Z_TURN + R_TURN * math.sin(arc)
        return x, z, arc
    x0 = R_TURN * (1 - math.cos(max_arc))
    z0 = Z_TURN + R_TURN * math.sin(max_arc)
    d = s - Z_TURN - R_TURN * max_arc
    return x0 + d * math.sin(max_arc), z0 + d * math.cos(max_arc), max_arc


# 순록: 초속 11m, 13초쯤 꺾는 지점 도달 (s=150 @ t≈12.9)
def deer_s(t):
    return 8 + 11 * t


# SUV: 20m 뒤. 15~20초 미끄러지며 속도가 줄고, 21초부터 다시 붙는다
def car_s(t):
    base = 11 * t - 12
    if t > 15:
        base -= 6 * smooth((t - 15) / 5)        # 미끄러지며 6m 손해
    if t > 21:
        base += 4 * smooth((t - 21) / 6)        # 다시 붙음
    return base


def car_drift(t):
    """차 방향이 길보다 더 돌아간 각도(오버스티어)와 바깥쪽 밀림(m)."""
    if t < 14.6:
        return 0.0, 0.0
    if t < 16.6:
        k = smooth((t - 14.6) / 2.0)
        return math.radians(38) * k, -2.8 * k
    if t < 19.5:
        k = smooth((t - 16.6) / 2.9)
        return math.radians(lerp(38, -12, k)), lerp(-2.8, -1.5, k)
    if t < 23.5:
        k = smooth((t - 19.5) / 4.0)
        return math.radians(lerp(-12, 0, k)), lerp(-1.5, 0, k)
    return 0.0, 0.0


def car_pose(t):
    s = car_s(t)
    x, z, h = path_point(s)
    drift, lat = car_drift(t)
    # 바깥쪽(길 왼쪽 법선)으로 밀림
    x += lat * math.cos(h)
    z += -lat * math.sin(h)
    bump = 0.04 * math.sin(t * 23) + 0.03 * math.sin(t * 37)
    roll = (0.10 * math.sin(t * 5.1) * 0.2) + (-0.09 * math.sin(drift * 2.5) if drift else 0)
    return np.array([x, bump, z]), h + drift, roll


def deer_pose(t):
    s = deer_s(t)
    x, z, h = path_point(s)
    # 꺾을 때 순록은 길보다 더 날카롭게 오른쪽 설원으로
    if s > Z_TURN - 6:
        k = smooth((s - (Z_TURN - 6)) / 14)
        h = h + math.radians(25) * k * (1 - smooth((s - Z_TURN - 20) / 20))
        x += 5 * k
    return np.array([x, 0.0, z]), h


# ---------------------------------------------------------------- 덩어리
class Box:
    __slots__ = ("c", "size", "col", "R", "skip")

    def __init__(self, c, size, col, R=None, skip=()):
        self.c = np.asarray(c, float)
        self.size = np.asarray(size, float)
        self.col = col
        self.R = np.eye(3) if R is None else R
        self.skip = skip   # 그리지 않을 면 ("front" 등)


FACES = {  # 면 → 꼭짓점 번호, 바깥 법선
    "left": ((0, 3, 7, 4), (-1, 0, 0)), "right": ((1, 5, 6, 2), (1, 0, 0)),
    "bottom": ((0, 4, 5, 1), (0, -1, 0)), "top": ((3, 2, 6, 7), (0, 1, 0)),
    "back": ((0, 1, 2, 3), (0, 0, -1)), "front": ((4, 7, 6, 5), (0, 0, 1)),
}
CORNERS = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
                    [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]], float) * 0.5


def place(boxes, pos, yaw, roll=0.0, pitch=0.0):
    """로컬 상자들을 월드로 (pos · yaw · roll)."""
    R = rot_y(yaw) @ rot_z(roll) @ rot_x(pitch)
    out = []
    for b in boxes:
        out.append(Box(pos + R @ b.c, b.size, b.col, R @ b.R, b.skip))
    return out


C_SUV = (88, 104, 92)
C_SUV_D = (60, 68, 62)
C_TIRE = (40, 40, 42)
C_DEER = (128, 112, 96)
C_DEER_L = (200, 196, 188)
C_SKIN = (196, 160, 140)
C_HAT = (112, 104, 96)
C_COAT = (98, 104, 80)
C_TREE = (70, 78, 74)
C_TRUNK = (60, 56, 52)
C_SNOW_TREE = (226, 230, 234)


def suv_local(t, cabin=True, interior=False, steer=0.0):
    b = [
        Box((0, 0.85, 0), (2.0, 0.9, 4.3), C_SUV),                 # 몸통
        Box((0, 0.48, 2.25), (2.1, 0.28, 0.2), C_SUV_D),           # 앞 범퍼 가드
        Box((0, 2.08, -0.5), (1.7, 0.08, 1.8), C_SUV_D),           # 루프랙
    ]
    if cabin:
        b.append(Box((0, 1.65, -0.45), (1.85, 0.75, 2.5), C_SUV,
                     skip=("front", "left", "right") if interior else ()))
    spin = t * 25
    for sx in (-1, 1):
        for sz in (-1, 1):
            wy = steer if sz > 0 else 0.0
            b.append(Box((sx * 1.0, 0.42, sz * 1.35), (0.34, 0.84, 0.84), C_TIRE,
                         R=rot_y(wy) @ rot_x(spin)))
    return b


def deer_local(t, gait=1.0):
    ph = t * 9 * gait
    b = [
        Box((0, 1.1, 0), (0.55, 0.6, 1.45), C_DEER),               # 몸
        Box((0, 1.5, 0.75), (0.32, 0.55, 0.32), C_DEER_L, R=rot_x(-0.6)),   # 목 (흰 털)
        Box((0, 1.82, 0.98), (0.26, 0.26, 0.5), C_DEER),           # 머리
        Box((-0.25, 2.25, 0.85), (0.06, 0.7, 0.06), C_DEER_L, R=rot_z(0.5)),   # 뿔
        Box((0.25, 2.25, 0.85), (0.06, 0.7, 0.06), C_DEER_L, R=rot_z(-0.5)),
        Box((-0.45, 2.55, 0.75), (0.05, 0.4, 0.05), C_DEER_L, R=rot_z(1.1)),
        Box((0.45, 2.55, 0.75), (0.05, 0.4, 0.05), C_DEER_L, R=rot_z(-1.1)),
    ]
    for i, (sx, sz) in enumerate(((-1, 1), (1, 1), (-1, -1), (1, -1))):
        a = 0.7 * math.sin(ph + (0 if i in (0, 3) else math.pi))
        leg = Box((sx * 0.18, 0.42, sz * 0.55), (0.1, 0.85, 0.1), C_DEER)
        # 엉덩이·어깨를 축으로 흔들기
        pivot = np.array([sx * 0.18, 0.85, sz * 0.55])
        R = rot_x(a)
        leg.c = pivot + R @ (leg.c - pivot)
        leg.R = R
        b.append(leg)
    # 몸통 오르내림
    bob = 0.12 * abs(math.sin(ph))
    for x in b:
        x.c = x.c + np.array([0, bob, 0])
    return b


def hunter_local(expr=0.0, lean=0.0, steer=0.0, t=0.0):
    """운전석(차 왼쪽 x=-0.45). expr 0 = 집중, 1 = 급박."""
    hx, hy, hz = -0.45, 1.62, -0.05
    head = [
        Box((0, 0, 0), (0.26, 0.3, 0.27), C_SKIN),                          # 머리
        Box((0, 0.2, -0.01), (0.33, 0.14, 0.33), C_HAT),                    # 우샨카
        Box((-0.17, 0.02, 0), (0.06, 0.24, 0.2), C_HAT, R=rot_z(0.15 * math.sin(t * 13) * expr)),  # 귀마개
        Box((0.17, 0.02, 0), (0.06, 0.24, 0.2), C_HAT, R=rot_z(-0.15 * math.sin(t * 13) * expr)),
        Box((0, -0.1, 0.1), (0.24, 0.12, 0.1), (70, 58, 50)),               # 수염
    ]
    # 얼굴: 눈썹 · 눈 · 입 (앞면 z=+0.14)
    eye_h = lerp(0.025, 0.05, expr)
    brow_a = lerp(0.0, 0.35, expr)
    mouth_h = lerp(0.015, 0.05, expr)
    head += [
        Box((-0.065, 0.035, 0.137), (0.06, eye_h, 0.01), (245, 245, 245)),
        Box((0.065, 0.035, 0.137), (0.06, eye_h, 0.01), (245, 245, 245)),
        Box((-0.065, 0.035, 0.143), (0.022, 0.022, 0.01), (20, 20, 20)),
        Box((0.065, 0.035, 0.143), (0.022, 0.022, 0.01), (20, 20, 20)),
        Box((-0.065, 0.085, 0.14), (0.08, 0.018, 0.012), (60, 46, 40), R=rot_z(-brow_a)),
        Box((0.065, 0.085, 0.14), (0.08, 0.018, 0.012), (60, 46, 40), R=rot_z(brow_a)),
        Box((0, -0.065, 0.15), (0.11, mouth_h, 0.012), (60, 30, 30)),
    ]
    if expr > 0.5:   # 악문 이
        head.append(Box((0, -0.065, 0.157), (0.1, 0.012, 0.006), (235, 230, 220)))
    R = rot_z(lean) @ rot_x(-0.05 * expr)
    out = [Box(np.array([hx, hy, hz]) + R @ b.c, b.size, b.col, R @ b.R) for b in head]
    out.append(Box((hx + lean * 0.3, 1.18, -0.15), (0.5, 0.6, 0.32), C_COAT, R=rot_z(lean * 0.6)))  # 몸
    # 팔 → 핸들
    wheel_c = np.array([hx, 1.25, 0.42])
    for sgn in (-1, 1):
        a = steer + sgn * 1.2
        hand = wheel_c + np.array([0.17 * math.sin(a), 0.17 * math.cos(a) * 0.9, -0.03])
        sh = np.array([hx + sgn * 0.24, 1.38, -0.12])
        mid = (hand + sh) / 2
        d = hand - sh
        ln = float(np.linalg.norm(d))
        yaw = math.atan2(d[0], d[2])
        pit = -math.asin(max(-1, min(1, d[1] / ln)))
        out.append(Box(mid, (0.11, 0.11, ln), C_COAT, R=rot_y(yaw) @ rot_x(pit)))
        out.append(Box(hand, (0.08, 0.08, 0.08), (50, 40, 36)))
    # 핸들 (조각 8개 링)
    for k in range(8):
        a = steer + k * math.pi / 4
        p = wheel_c + np.array([0.17 * math.sin(a), 0.17 * math.cos(a) * 0.9, 0])
        out.append(Box(p, (0.07, 0.07, 0.04), (30, 30, 30), R=rot_z(-a)))
    out.append(Box((hx, 1.0, 0.75), (0.08, 0.08, 0.6), (30, 30, 30), R=rot_x(0.9)))   # 핸들 축
    out.append(Box((0, 1.05, 0.85), (1.8, 0.3, 0.35), (54, 54, 56)))                   # 대시보드
    out.append(Box((-0.45, 1.05, -0.45), (0.55, 0.9, 0.2), (52, 50, 48)))             # 등받이
    return out


# ---------------------------------------------------------------- 나무 · 땅
def make_trees(seed=7):
    rnd = random.Random(seed)
    pts = np.array([path_point(s)[:2] for s in np.arange(-30, 340, 2.0)])
    cams = np.array([SIDE_CAM[[0, 2]]])
    trees = []
    for _ in range(1400):
        x = rnd.uniform(-90, 140)
        z = rnd.uniform(-60, 320)
        if np.min(np.sum((pts - (x, z)) ** 2, axis=1)) < 7.5 ** 2:
            continue
        if np.min(np.sum((cams - (x, z)) ** 2, axis=1)) < 14 ** 2:
            continue
        if 3 < x < SIDE_CAM[0] + 6 and 128 < z < 182:   # 5번 장면 카메라와 미끄러지는 차 사이
            continue
        # 꺾인 뒤 오른쪽은 트인 설원 (나무 드묾)
        if x > 9 and z > Z_TURN - 15 and z < 290 and rnd.random() < 0.93:
            continue
        h = rnd.uniform(7, 14)
        trees.append((x, z, h, rnd.random() < 0.22))   # True = 자작나무(가는 기둥)
    return trees


def tree_boxes(trees, cam, maxd):
    out = []
    for x, z, h, birch in trees:
        if (x - cam[0]) ** 2 + (z - cam[2]) ** 2 > maxd ** 2:
            continue
        if birch:
            out.append(Box((x, h * 0.45, z), (0.35, h * 0.9, 0.35), (205, 205, 200)))
            out.append(Box((x, h * 0.75, z), (2.2, h * 0.35, 2.2), C_TREE))
        else:
            out.append(Box((x, 0.8, z), (0.5, 1.6, 0.5), C_TRUNK))
            out.append(Box((x, 1.6 + h * 0.17, z), (3.6, h * 0.34, 3.6), C_TREE))
            out.append(Box((x, 1.6 + h * 0.5, z), (2.5, h * 0.32, 2.5), C_TREE))
            out.append(Box((x, 1.6 + h * 0.78, z), (1.3, h * 0.26, 1.3), C_SNOW_TREE))
    return out


# ---------------------------------------------------------------- 카메라 · 그리기
SKY_TOP = np.array([150, 160, 172])
SKY_BOT = np.array([212, 216, 222])
FOG = np.array([214, 218, 224])
GROUND = (232, 235, 240)
ROAD = (196, 200, 206)
LIGHT = norm(np.array([-0.4, 0.8, -0.3]))


class Cam:
    def __init__(self, pos, look, fov=55, roll=0.0):
        self.pos = np.asarray(pos, float)
        f = norm(np.asarray(look, float) - self.pos)
        r = norm(np.cross(np.array([0, 1.0, 0]), f))
        u = np.cross(f, r)
        if roll:
            c, s = math.cos(roll), math.sin(roll)
            r, u = r * c + u * s, -r * s + u * c
        self.M = np.stack([r, u, f])   # 월드 → 카메라
        self.fov = fov


class Renderer:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.f = None
        sky = np.zeros((H, W, 3), np.uint8)
        for y in range(H):
            k = y / H
            sky[y, :] = (SKY_TOP * (1 - k) + SKY_BOT * k).astype(np.uint8)
        self.sky = Image.fromarray(sky)

    def begin(self, cam):
        self.cam = cam
        self.f = (self.W / 2) / math.tan(math.radians(cam.fov) / 2)
        self.tx = (self.W / 2) / self.f * 1.05
        self.ty = (self.H / 2) / self.f * 1.05
        self.img = self.sky.copy()
        self.d = ImageDraw.Draw(self.img)
        self.polys = []

    def to_cam(self, P):
        return (np.asarray(P) - self.cam.pos) @ self.cam.M.T

    def clip_project(self, Pc, near=0.08):
        out = []
        n = len(Pc)
        for i in range(n):
            a, b = Pc[i], Pc[(i + 1) % n]
            ain, bin_ = a[2] > near, b[2] > near
            if ain:
                out.append(a)
            if ain != bin_:
                t = (near - a[2]) / (b[2] - a[2])
                out.append(a + (b - a) * t)
        if len(out) < 3:
            return None
        return [(self.W / 2 + p[0] * self.f / p[2], self.H / 2 - p[1] * self.f / p[2]) for p in out]

    def fog(self, col, dist, k=0.0065):
        a = 1 - math.exp(-dist * k)
        return tuple(int(c * (1 - a) + FOG[i] * a) for i, c in enumerate(col))

    def flat(self, P, col, fog=True):
        """땅 위 평면 (먼저 그림, 정렬 없음)."""
        Pc = self.to_cam(P)
        pts = self.clip_project(Pc)
        if pts:
            dist = float(np.mean(np.linalg.norm(Pc, axis=1)))
            self.d.polygon(pts, fill=self.fog(col, dist * 0.7) if fog else col)

    def box(self, b):
        # 화면 밖 덩어리는 미리 버림 (속도)
        cc = (b.c - self.cam.pos) @ self.cam.M.T
        r = 0.5 * float(math.sqrt(b.size @ b.size))
        if cc[2] + r < 0.08:
            return
        if cc[2] > 0 and (abs(cc[0]) - r > cc[2] * self.tx or abs(cc[1]) - r > cc[2] * self.ty):
            return
        V = b.c + (CORNERS * b.size) @ b.R.T
        Vc = (V - self.cam.pos) @ self.cam.M.T
        for name, (idx, n) in FACES.items():
            if name in b.skip:
                continue
            nw = b.R @ np.array(n, float)
            center = b.c + nw * (0.5 * float(abs(np.array(n) @ b.size)))
            if np.dot(nw, self.cam.pos - center) <= 0:
                continue   # 뒷면
            Pc = Vc[list(idx)]
            pts = self.clip_project(Pc)
            if not pts:
                continue
            shade = 0.62 + 0.38 * max(0.0, float(np.dot(nw, LIGHT)))
            col = tuple(min(255, int(c * shade)) for c in b.col)
            dist = float(np.linalg.norm(cc + (center - b.c) @ self.cam.M.T))
            if b.size.min() <= 0.013:
                dist -= 0.25   # 얼굴 부품(눈·눈썹·입)은 머리 면보다 앞에
            self.polys.append((dist, pts, self.fog(col, dist)))

    def flush(self):
        self.polys.sort(key=lambda p: -p[0])
        for _, pts, col in self.polys:
            self.d.polygon(pts, fill=col, outline=tuple(max(0, c - 28) for c in col))
        self.polys = []


# ---------------------------------------------------------------- 눈 (화면 · 월드)
class Snow:
    def __init__(self, W, H, n=420, seed=3):
        r = np.random.default_rng(seed)
        self.p = r.random((n, 2)) * [W, H]
        self.z = r.uniform(0.3, 1.0, n)
        self.W, self.H = W, H

    def draw(self, img, t, wind=(0.0, 0.0), streak=1.0):
        d = ImageDraw.Draw(img)
        vx, vy = wind
        for (x, y), z in zip(self.p, self.z):
            sp = 60 * z
            px = (x + t * (vx * z * 200 + 20 * z)) % self.W
            py = (y + t * sp * 2 + t * vy * z * 120) % self.H
            r = 1.2 + 2.6 * z
            lx, ly = (vx * z * 18 * streak, (6 + vy * 10) * z * streak)
            d.line([(px, py), (px - lx, py - ly)], fill=(250, 251, 253), width=max(1, int(r)))


def spray_boxes(car_pos, car_yaw, t, amount=1.0, seed=0):
    """뒷바퀴에서 튀는 눈 덩어리 (흰 작은 상자)."""
    rnd = random.Random(int(t * FPS) * 31 + seed)
    out = []
    R = rot_y(car_yaw)
    for _ in range(int(26 * amount)):
        age = rnd.random()
        side = rnd.choice((-1, 1))
        loc = np.array([side * (1.0 + age * rnd.uniform(0, 2.5)),
                        0.3 + age * rnd.uniform(0.5, 2.2) - age * age * 1.2,
                        -1.6 - age * rnd.uniform(1, 3)])
        sz = 0.15 + age * 0.4
        out.append(Box(car_pos + R @ loc, (sz, sz, sz), (244, 246, 250)))
    return out


# ---------------------------------------------------------------- 장면 (board.json 장면표와 같은 시간)
SHOTS = [
    (0.0, 4.0, "1", "하이 앵글 드론 · 순록과 SUV"),
    (4.0, 8.0, "2", "범퍼 높이 트래킹 · 눈을 튀기며"),
    (8.0, 11.5, "3", "운전석 정면 · 노려보는 사냥꾼"),
    (11.5, 15.0, "4", "POV · 순록이 오른쪽으로 꺾음"),
    (15.0, 20.0, "5", "측면 와이드 · 뒤가 미끄러짐"),
    (20.0, 25.0, "6", "얼굴 클로즈업 · 급박하게 카운터 스티어"),
    (25.0, 30.0, "7", "설원으로 다시 따라붙음"),
]


def shot_at(t):
    for i, (a, b, *_rest) in enumerate(SHOTS):
        if a <= t < b:
            return i
    return len(SHOTS) - 1


def shake(t, amp, freq=1.0, seed=0.0):
    return np.array([amp * (math.sin(t * 17.3 * freq + seed) + 0.6 * math.sin(t * 31.1 * freq + 1.3 + seed)),
                     amp * (math.sin(t * 21.7 * freq + 0.7 + seed) + 0.5 * math.sin(t * 43.9 * freq + seed)),
                     0.0])


def world_to(pos, yaw, local):
    return pos + rot_y(yaw) @ np.asarray(local, float)


def build(t):
    """t초 → (카메라, 그릴 것 옵션)."""
    i = shot_at(t)
    a, b = SHOTS[i][0], SHOTS[i][1]
    u = (t - a) / (b - a)
    cp, cy, croll = car_pose(t)
    dp, dy = deer_pose(t)
    opt = {"cabin": True, "interior": False, "hunter": False, "spray": 0.6, "frame": None, "wind": (0.0, 0.0)}
    steer = 0.0
    drift, _ = car_drift(t)
    if 11.8 < t < 15:
        steer = math.radians(70) * smooth((t - 12.6) / 0.6)
    if t >= 15:
        steer = math.radians(lerp(70, -120, smooth((t - 15.5) / 2.5)))
    if t >= 19:
        steer = math.radians(lerp(-120, 20, smooth((t - 19) / 4)))
    if t >= 23.5:
        steer = math.radians(lerp(20, 0, smooth((t - 23.5) / 1.5)))
    opt["steer"] = steer

    if i == 0:      # 드론: 뒤 위에서 앞으로 미끄러짐
        mid = (cp + dp) / 2
        pos = world_to(cp, 0, (lerp(-14, -6, u), lerp(32, 24, u), lerp(-30, -18, u)))
        cam = Cam(pos, mid + np.array([0, 0, 6]), fov=58)
        opt["wind"] = (0.1, 0.0)
    elif i == 1:    # 범퍼 높이, 차 뒤
        pos = world_to(cp, cy, (0.9, 0.9, -10.5 + 1.5 * u)) + shake(t, 0.05)
        cam = Cam(pos, dp + np.array([0, 0.6, 0]), fov=58)
        opt["spray"] = 0.8
        opt["wind"] = (0.0, -0.4)
    elif i == 2:    # 보닛 위에서 운전석을 정면으로
        pos = world_to(cp, cy, (-0.45, 1.75, lerp(2.3, 1.9, u))) + shake(t, 0.012, 1.4)
        look = world_to(cp, cy, (-0.45, 1.6, -0.05))
        cam = Cam(pos, look, fov=40, roll=croll * 0.5)
        opt.update(cabin=True, interior=True, hunter=True, expr=0.15, frame="windshield", spray=0.0)
        opt["wind"] = (0.0, 1.2)
    elif i == 3:    # 운전석 시점, 순록을 따라 오른쪽으로 휙
        pos = world_to(cp, cy, (-0.45, 1.85, 0.0)) + shake(t, 0.03, 1.2)
        ahead = world_to(cp, cy, (0, 1.4, 30))
        k = smooth((t - 12.4) / 1.1)
        look = ahead * (1 - k) + (dp + np.array([0, 1.2, 0])) * k
        cam = Cam(pos, look, fov=62, roll=-0.06 * k)
        opt.update(cabin=False, interior=True, hunter=False, frame="pov", spray=0.0)
        opt["wind"] = (-1.0 * k, 0.6)
    elif i == 4:    # 측면 와이드, 꺾이는 지점 왼쪽 바깥에서 패닝
        pos = SIDE_CAM + shake(t, 0.03, 0.6)
        look = cp * 0.8 + dp * 0.2 + np.array([0, 1.0, 0])
        cam = Cam(pos, look, fov=44)
        opt["spray"] = 2.2 * smooth((t - 15) / 1.2) * (1 - 0.6 * smooth((t - 19) / 1))
        opt["wind"] = (0.5, 0.0)
    elif i == 5:    # 조수석 쪽에서 얼굴 3/4, 강한 흔들림
        sh = shake(t, 0.025, 1.8) * (1.4 if t < 22.5 else 0.8)
        pos = world_to(cp, cy, (0.02, 1.72, 1.1)) + sh
        look = world_to(cp, cy, (-0.42, 1.6, -0.02))
        cam = Cam(pos, look, fov=46, roll=croll + 0.05 * math.sin(t * 9))
        opt.update(cabin=True, interior=True, hunter=True, expr=1.0, spray=0.0, frame="side")
        opt["lean"] = 0.22 * math.sin(drift * 3) if drift else 0.12 * math.sin(t * 6) * (1 - smooth((t - 23) / 2))
        opt["wind"] = (1.2, 0.3)
    else:           # 뒤쪽 높은 곳에서 따라가다 멈춤
        anchor_t = min(t, 26.5)
        ap, ay, _ = car_pose(anchor_t)
        pos = world_to(ap, ay, (-3.0, 5.5, -13))
        cam = Cam(pos, cp * 0.6 + dp * 0.4 + np.array([0, 1.0, 0]), fov=50)
        opt["spray"] = 1.0
        opt["wind"] = (0.3, -0.1)
    return cam, cp, cy, croll, dp, dy, opt


def render_frame(R, snow, trees, t, font, small, label=True):
    cam, cp, cy, croll, dp, dy, opt = build(t)
    R.begin(cam)
    # 땅 (카메라 주변 큰 사각형)
    c = cam.pos
    for gx in (-1, 0):
        for gz in (-1, 0):
            R.flat([(c[0] + gx * 400, 0, c[2] + gz * 400), (c[0] + (gx + 1) * 400, 0, c[2] + gz * 400),
                    (c[0] + (gx + 1) * 400, 0, c[2] + (gz + 1) * 400), (c[0] + gx * 400, 0, c[2] + (gz + 1) * 400)], GROUND)
    # 길 (바퀴 자국 2줄 + 길 바닥)
    step = 4.0
    for s in np.arange(-20, 330, step):
        if abs(s - (car_s(t))) > 220:
            continue
        x1, z1, h1 = path_point(s)
        x2, z2, h2 = path_point(s + step)
        for off, w, col in ((0, 3.2, ROAD), (-1.0, 0.35, (176, 180, 188)), (1.0, 0.35, (176, 180, 188))):
            p = []
            for (x, z, h), sg in (((x1, z1, h1), -1), ((x2, z2, h2), -1), ((x2, z2, h2), 1), ((x1, z1, h1), 1)):
                lo = off + sg * w
                p.append((x + lo * math.cos(h), 0.01, z - lo * math.sin(h)))
            p = [p[0], p[1], p[2], p[3]]
            R.flat(p, col)
    # 덩어리
    for b in tree_boxes(trees, cam.pos, 140):
        R.box(b)
    gait = 1.25 if 12 < t < 16 else 1.0
    for b in place(deer_local(t, gait), dp, dy):
        R.box(b)
    car = suv_local(t, cabin=opt["cabin"], interior=opt["interior"], steer=opt["steer"] * 0.25)
    if opt["hunter"]:
        car += hunter_local(opt.get("expr", 0.0), opt.get("lean", 0.0), opt["steer"], t)
    for b in place(car, cp, cy, croll):
        R.box(b)
    if opt["spray"] > 0:
        for b in spray_boxes(cp, cy, t, opt["spray"]):
            R.box(b)
    R.flush()
    img = R.img
    W, H = R.W, R.H
    # 차 안 프레임 (2D 덧그림)
    d = ImageDraw.Draw(img)
    dark = (34, 34, 36)
    if opt["frame"] == "windshield":
        bw = int(W * 0.07)
        d.rectangle([0, 0, W, int(H * 0.08)], fill=dark)
        d.rectangle([0, int(H * 0.9), W, H], fill=(70, 80, 72))
        d.polygon([(0, 0), (bw * 2, 0), (bw, H), (0, H)], fill=dark)
        d.polygon([(W, 0), (W - bw * 2, 0), (W - bw, H), (W, H)], fill=dark)
        # 와이퍼
        a = math.radians(-70 + 140 * (0.5 + 0.5 * math.sin(t * 3.4)))
        px, py = int(W * 0.3), int(H * 0.9)
        d.line([(px, py), (px + int(W * 0.42 * math.sin(a)), py - int(W * 0.42 * math.cos(a)))], fill=(20, 20, 20), width=max(3, W // 160))
    elif opt["frame"] == "pov":
        d.rectangle([0, 0, W, int(H * 0.1)], fill=dark)
        d.polygon([(0, 0), (int(W * 0.12), 0), (int(W * 0.04), int(H * 0.75)), (0, int(H * 0.75))], fill=dark)
        d.polygon([(W, 0), (W - int(W * 0.12), 0), (W - int(W * 0.04), int(H * 0.75)), (W, int(H * 0.75))], fill=dark)
        d.rectangle([0, int(H * 0.8), W, H], fill=(48, 48, 50))      # 대시보드
        # 핸들 (화면 아래 왼쪽)
        cx, cy2, r = int(W * 0.3), int(H * 1.02), int(H * 0.36)
        d.ellipse([cx - r, cy2 - r, cx + r, cy2 + r], outline=(20, 20, 20), width=max(6, W // 70))
        st = opt["steer"]
        for k in (0, 2.1, 4.2):
            a = st + k
            d.line([(cx, cy2), (cx + int(r * math.sin(a)), cy2 - int(r * math.cos(a)))], fill=(20, 20, 20), width=max(5, W // 110))
        # 장갑 낀 두 손
        for sg in (-1, 1):
            a = st + sg * 1.1
            hx, hy = cx + int(r * math.sin(a)), cy2 - int(r * math.cos(a))
            d.rectangle([hx - W // 40, hy - W // 50, hx + W // 40, hy + W // 50], fill=(66, 52, 44))
    elif opt["frame"] == "side":
        d.rectangle([0, 0, W, int(H * 0.06)], fill=dark)
    snow.draw(img, t, opt["wind"], streak=1.6 if opt["frame"] else 1.0)
    # 위아래 시네마 띠 + 정보
    bar = int(H * 0.06)
    d.rectangle([0, 0, W, bar], fill=(0, 0, 0))
    d.rectangle([0, H - bar, W, H], fill=(0, 0, 0))
    if label:
        i = shot_at(t)
        a, b, n, txt = SHOTS[i]
        d.text((int(W * 0.015), int(bar * 0.18)), f"S{n}  {txt}", font=font, fill=(255, 220, 120))
        d.text((W - int(W * 0.015), int(bar * 0.18)), f"{t:05.2f}s / 30.00", font=font, fill=(230, 230, 230), anchor="ra")
        d.text((int(W * 0.015), H - bar + int(bar * 0.22)), "BLOCKOUT ANIMATIC · 덩어리 모션 (최종 영상 아님)", font=small, fill=(170, 170, 170))
        # 장면 진행 막대
        d.rectangle([W - int(W * 0.25), H - int(bar * 0.6), W - int(W * 0.25) + int(W * 0.23 * (t - a) / (b - a)), H - int(bar * 0.4)], fill=(255, 220, 120))
    return img


def load_font(size):
    for p in ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
              str(ROOT / "data/fonts/Pretendard-Bold.otf"),
              "C:/Windows/Fonts/malgunbd.ttf"):
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--stills", action="store_true")
    ap.add_argument("--at", type=float, help="이 시각 한 장만 still.png")
    a = ap.parse_args()
    W, H = (640, 360) if a.draft else (1280, 720)
    R = Renderer(W, H)
    snow = Snow(W, H, n=260 if a.draft else 420)
    trees = make_trees()
    font, small = load_font(int(H * 0.03)), load_font(int(H * 0.022))

    if a.at is not None:
        render_frame(R, snow, trees, a.at, font, small).save(HERE / "_tmp_still.png")
        print(HERE / "_tmp_still.png")
        return
    if a.stills:
        out = HERE / "blockout"
        out.mkdir(exist_ok=True)
        bj = HERE / "board.json"
        board = json.loads(bj.read_text(encoding="utf-8"))
        picks = [2.6, 6.0, 10.0, 13.2, 17.0, 21.5, 27.5]
        sheet = Image.new("RGB", (W // 2 * 4, H // 2 * 2), (0, 0, 0))
        for k, tt in enumerate(picks):
            im = render_frame(R, snow, trees, tt, font, small)
            fp = out / f"scene{k + 1}.png"
            im.save(fp)
            sheet.paste(im.resize((W // 2, H // 2)), ((k % 4) * W // 2, (k // 4) * H // 2))
            for sc in board["scenes"]:
                if sc["n"] == k + 1:
                    sc["blockout"] = f"boards/{HERE.name}/blockout/{fp.name}"
        sheet.save(HERE / "blockout" / "contact_sheet.png")
        bj.write_text(json.dumps(board, ensure_ascii=False, indent=2), encoding="utf-8")
        print(out)
        return

    import imageio_ffmpeg
    dst = HERE / ("animatic_draft.mp4" if a.draft else "animatic.mp4")
    wr = imageio_ffmpeg.write_frames(str(dst), (W, H), fps=FPS, codec="libx264", pix_fmt_out="yuv420p",
                                     output_params=["-crf", "20", "-preset", "medium"], macro_block_size=8)
    wr.send(None)
    n = int(DUR * FPS)
    for f in range(n):
        t = f / FPS
        wr.send(np.asarray(render_frame(R, snow, trees, t, font, small)).tobytes())
        if f % 48 == 0:
            print(f"{t:5.1f}s", flush=True, file=sys.stderr)
    wr.close()
    print(dst)


if __name__ == "__main__":
    main()
