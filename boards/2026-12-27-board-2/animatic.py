"""설원 매 사냥 — 덩어리(블록아웃) 애니매틱. 크레딧 안 씀, 이 PC 에서 렌더.

  .venv/bin/python boards/2026-12-27-board-2/animatic.py            # animatic.mp4 (30초 · 1280x720 · 24fps)
  .venv/bin/python boards/2026-12-27-board-2/animatic.py --stills    # 장면별 대표 컷 PNG → blockout/ + 보드에 연결
  .venv/bin/python boards/2026-12-27-board-2/animatic.py --draft     # 640x360 빠른 확인
  .venv/bin/python boards/2026-12-27-board-2/animatic.py --at 13.0   # 한 장만 _tmp_still.png

순록 추격 보드(2026-12-27-board)의 3D 덩어리 렌더러 · 숲 · 길을 그대로 쓴다 — 같은 숲, 길이 꺾이는 곳 옆 설원.
덩어리: 사냥꾼 드미트리(우샨카 · 올리브 재킷 · 소총) · 참매(몸 · 날개 · 꼬리) · 총알.
장면 시간·카메라는 board.json 장면표와 맞춘다
(1 매 위 부감 → 크레인 다운 → 2 사냥꾼 어깨 너머 → 3 방아쇠 → 4 불릿 캠 → 5 회피 슬로모션 → 6 급강하 → 7 넘어짐).
"""
import argparse
import importlib.util
import json
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FPS = 24
DUR = 30.0

# 순록 추격 보드의 렌더러를 빌려 쓴다 (같은 숲 · 같은 길 · 같은 덩어리 그리기)
_spec = importlib.util.spec_from_file_location("reindeer_animatic", ROOT / "boards" / "2026-12-27-board" / "animatic.py")
A = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(A)
Box, Cam, Renderer, Snow, place = A.Box, A.Cam, A.Renderer, A.Snow, A.place
rot_x, rot_y, rot_z, norm, smooth, lerp, shake = A.rot_x, A.rot_y, A.rot_z, A.norm, A.smooth, A.lerp, A.shake

C_SKIN, C_HAT, C_COAT = A.C_SKIN, A.C_HAT, A.C_COAT
C_PANTS = (70, 72, 64)
C_BOOT = (48, 42, 38)
C_GLOVE = (66, 52, 44)
C_WOOD = (110, 78, 52)
C_STEEL = (58, 60, 64)
C_HAWK = (112, 118, 126)
C_HAWK_D = (78, 82, 90)
C_HAWK_L = (214, 214, 210)
C_FOOT = (220, 180, 60)
C_FLASH = (255, 170, 60)

# ---------------------------------------------------------------- 자리 (길이 오른쪽으로 꺾이는 곳 옆 트인 설원)
H0 = np.array([16.0, 0.0, 176.0])          # 사냥꾼이 선 자리
CIRCLE_C = np.array([22.0, 38.0, 200.0])  # 매가 원을 그리는 중심 (지상 38m)
CIRCLE_R = 16.0
OMEGA = 0.30                               # rad/s
T_FIRE = 12.2
T_PASS = 16.2                              # 총알이 매 옆을 스침
T_DIVE = 19.5
T_HIT = 24.45                              # 매가 사냥꾼 머리 자리를 스침
T_FALL = 24.0


def circle(t):
    a = 0.6 + OMEGA * t
    p = CIRCLE_C + np.array([CIRCLE_R * math.cos(a), 1.2 * math.sin(t * 0.9), CIRCLE_R * math.sin(a)])
    v = np.array([-CIRCLE_R * OMEGA * math.sin(a), 0.0, CIRCLE_R * OMEGA * math.cos(a)])
    return p, v


def head_point():
    return H0 + np.array([0.0, 1.85, 0.0])


def dive_ctrl():
    p1, v1 = circle(T_DIVE)
    return p1, p1 + np.array([0, 7.0, 0]) + norm(v1) * 6.0, head_point() + np.array([-0.6, 0.2, -0.8])


def hawk_state(t):
    """→ 위치, 속도 방향, 롤, 날개(0 펼침 · 1 접음), 발톱 내밀기(0~1)."""
    if t < T_DIVE:
        p, v = circle(t)
        roll = -0.35   # 원을 그리며 안쪽으로 기움
        fold, claw = 0.0, 0.0
        if 15.6 < t < 18.5:   # 몸을 비틀어 피함
            k = math.sin(math.pi * (t - 15.6) / 2.9)
            roll = -0.35 + 1.25 * k
            fold = 0.45 * k
            side = np.cross(norm(v), np.array([0, 1.0, 0]))
            p = p + side * 1.6 * k + np.array([0, -0.8 * k, 0])
        return p, norm(v), roll, fold, claw
    if t < T_HIT:
        p0, q, p2 = dive_ctrl()
        s = ((t - T_DIVE) / (T_HIT - T_DIVE)) ** 1.5
        p = (1 - s) ** 2 * p0 + 2 * (1 - s) * s * q + s ** 2 * p2
        d = 2 * (1 - s) * (q - p0) + 2 * s * (p2 - q)
        fold = smooth((t - T_DIVE) / 1.2) * 0.85
        claw = smooth((t - (T_HIT - 1.4)) / 1.0)
        return p, norm(d), 0.0, fold, claw
    # 스치고 다시 솟구침
    u = t - T_HIT
    p_end = dive_ctrl()[2]
    d_in = norm(p_end - dive_ctrl()[1])
    fwd = norm(np.array([d_in[0], 0.0, d_in[2]]))
    p = p_end + fwd * (9.0 * u) + np.array([0, 4.5 * u * u * 0.6 + 0.6 * u, 0])
    d = norm(fwd * 9.0 + np.array([0, 5.4 * u + 0.6, 0]))
    return p, d, 0.0, max(0.0, 0.85 - 1.2 * u), max(0.0, 1 - 2 * u)


def hawk_boxes(t):
    p, d, roll, fold, claw = hawk_state(t)
    flap = 0.0 if fold > 0.3 else 0.55 * math.sin(t * (7.0 if 15.6 < t < 18.5 else 3.2))
    b = [Box((0, 0, 0), (0.17, 0.15, 0.44), C_HAWK),
         Box((0, -0.04, 0.05), (0.13, 0.08, 0.32), C_HAWK_L),          # 줄무늬 흰 가슴
         Box((0, 0.04, 0.27), (0.12, 0.12, 0.13), C_HAWK_D),           # 머리
         Box((0, 0.02, 0.36), (0.04, 0.04, 0.06), (40, 40, 44)),       # 부리
         Box((0, 0.0, -0.33), (0.2 - 0.08 * fold, 0.03, 0.26), C_HAWK_D)]   # 꼬리
    span = 0.52 * (1 - 0.55 * fold)
    sweep = -0.9 * fold
    for sg in (-1, 1):
        a = sg * flap
        R = rot_y(-sg * sweep) @ rot_z(a)
        joint = np.array([sg * 0.08, 0.03, 0.04])
        b.append(Box(joint + R @ np.array([sg * span / 2, 0, 0]), (span, 0.03, 0.24), C_HAWK, R=R))
    if claw > 0:
        for sg in (-1, 1):
            b.append(Box((sg * 0.05, -0.12, 0.1 + 0.18 * claw), (0.04, 0.05, 0.12), C_FOOT, R=rot_x(-1.2 * claw)))
    yaw = math.atan2(d[0], d[2])
    pitch = -math.asin(max(-1.0, min(1.0, d[1])))
    return place(b, p, yaw, roll, pitch), p


# ---------------------------------------------------------------- 사냥꾼
def aim_target(t):
    if t < 9.0:
        return circle(t)[0]
    fire_t = circle(T_PASS)[0]
    if t < 9.8:
        return circle(t)[0] * (1 - smooth((t - 9.0) / 0.8)) + fire_t * smooth((t - 9.0) / 0.8)
    if t < T_DIVE:
        return fire_t
    return hawk_state(t)[0]   # 다시 매를 올려다봄


def hunter_yaw(t):
    tgt = aim_target(min(t, T_FALL))
    v = tgt - H0
    return math.atan2(v[0], v[2])


def aim_pitch(t):
    tgt = aim_target(min(t, T_FALL))
    v = tgt - (H0 + np.array([0, 1.5, 0]))
    p = math.atan2(v[1], math.hypot(v[0], v[2]))
    if T_FIRE < t < T_FIRE + 0.5:
        p += 0.18 * math.exp(-(t - T_FIRE) * 9)       # 반동
    if 19.5 < t < 23.0:                                  # 다시 장전하려고 총을 내림
        p = lerp(p, -0.3, smooth((t - 19.5) / 1.0))
    if t >= 23.0:
        p = lerp(-0.3, 0.2, smooth((t - 23.0) / 0.6))
    return p


def seg(a, b, w, col):
    d = b - a
    ln = float(np.linalg.norm(d))
    yaw = math.atan2(d[0], d[2])
    pit = -math.asin(max(-1, min(1, d[1] / ln)))
    return Box((a + b) / 2, (w, w, ln), col, R=rot_y(yaw) @ rot_x(pit))


def rifle_frame(t):
    """사냥꾼 로컬(앞 +z) 소총: 개머리판 끝 S, 방향 d."""
    p = aim_pitch(t)
    S = np.array([0.16, 1.48, 0.08])
    d = np.array([0.0, math.sin(p), math.cos(p)])
    return S, d


def rifle_boxes(S, d, finger=0.0):
    up = norm(np.cross(d, np.array([1.0, 0, 0])))
    R = rot_x(-math.asin(max(-1, min(1, d[1]))))
    b = [Box(S + d * 0.22, (0.06, 0.12, 0.44), C_WOOD, R=R),             # 개머리판
         Box(S + d * 0.62, (0.05, 0.07, 0.4), C_WOOD, R=R),              # 총몸
         Box(S + d * 0.78 + up * 0.04, (0.03, 0.03, 0.75), C_STEEL, R=R),   # 총열
         Box(S + d * 0.5 + up * 0.08, (0.035, 0.04, 0.22), C_STEEL, R=R),   # 조준경
         Box(S + d * 0.4 - up * 0.075, (0.02, 0.06, 0.03), C_STEEL, R=R @ rot_x(0.5 * finger)),   # 방아쇠
         Box(S + d * 0.4 - up * 0.115, (0.018, 0.012, 0.13), C_STEEL, R=R)]                        # 방아쇠울
    return b


def closeup_boxes(t, finger):
    """방아쇠 클로즈업 — 소총 · 장갑 낀 손 · 검지만."""
    S, d = rifle_frame(t)
    yaw = hunter_yaw(t)
    up = norm(np.cross(d, np.array([1.0, 0, 0])))
    R = rot_x(-math.asin(max(-1, min(1, d[1]))))
    trig = S + d * 0.4 - up * 0.07
    out = rifle_boxes(S, d, finger)
    out.append(Box(trig + up * 0.02 - d * 0.1 + np.array([-0.05, 0, 0]), (0.09, 0.1, 0.12), C_GLOVE, R=R))   # 손 (총 너머 쪽)
    out.append(Box(trig - up * 0.06 - d * 0.18, (0.08, 0.07, 0.16), C_GLOVE, R=R))                               # 손목
    fa = 0.9 * finger
    fR = R @ rot_x(fa)
    out.append(Box(trig - up * 0.005 + fR @ np.array([0.0, 0.0, -0.04]) + np.array([0.03, 0, 0]), (0.028, 0.028, 0.085), (92, 74, 62), R=fR))   # 검지
    out.append(Box(S + d * 0.15 + np.array([0.12, -0.25, -0.2]), (0.6, 0.6, 0.5), C_COAT))   # 뒤 흐린 재킷
    return place(out, H0, yaw)


def hunter_boxes(t, finger=0.0):
    """월드 덩어리 (넘어짐 포함) · 소총이 튕겨 나가면 따로."""
    fall = smooth((t - T_FALL) / 0.9)
    S, d = rifle_frame(min(t, T_FALL))
    head_tilt = -0.25 if t < 9 else -0.12
    head = [Box((0, 1.68, 0.02), (0.25, 0.29, 0.26), C_SKIN),
            Box((0, 1.87, 0.0), (0.33, 0.14, 0.33), C_HAT),
            Box((-0.17, 1.7, 0), (0.06, 0.24, 0.2), C_HAT), Box((0.17, 1.7, 0), (0.06, 0.24, 0.2), C_HAT),
            Box((0, 1.58, 0.12), (0.24, 0.12, 0.08), (70, 58, 50))]
    pivot = np.array([0, 1.52, 0])
    Rh = rot_x(head_tilt * (1 - fall))
    out = [Box(pivot + Rh @ (b.c - pivot), b.size, b.col, Rh @ b.R) for b in head]
    out += [Box((-0.12, 0.43, 0), (0.18, 0.86, 0.2), C_PANTS), Box((0.12, 0.43, 0), (0.18, 0.86, 0.2), C_PANTS),
            Box((-0.12, 0.06, 0.04), (0.2, 0.12, 0.3), C_BOOT), Box((0.12, 0.06, 0.04), (0.2, 0.12, 0.3), C_BOOT),
            Box((0, 1.18, 0), (0.52, 0.68, 0.34), C_COAT)]
    has_rifle = t < T_FALL + 0.15
    if has_rifle:
        trig = S + d * 0.4 - np.array([0, 0.05, 0])
        fore = S + d * 0.72
        out.append(seg(np.array([0.26, 1.42, 0.0]), trig, 0.11, C_COAT))
        out.append(seg(np.array([-0.26, 1.42, 0.0]), fore, 0.11, C_COAT))
        out.append(Box(trig, (0.09, 0.09, 0.09), C_GLOVE))
        out.append(Box(fore, (0.09, 0.09, 0.09), C_GLOVE))
        out += rifle_boxes(S, d, finger)
    else:   # 넘어지며 팔을 뻗음
        out.append(seg(np.array([0.26, 1.42, 0.0]), np.array([0.6, 1.9, 0.2]), 0.11, C_COAT))
        out.append(seg(np.array([-0.26, 1.42, 0.0]), np.array([-0.5, 1.0, 0.4]), 0.11, C_COAT))
    yaw = hunter_yaw(t)
    side = np.array([math.cos(yaw), 0, -math.sin(yaw)])   # 사냥꾼 오른쪽
    pos = H0 + side * (-0.9 * fall) + np.array([0, -0.1 * fall, 0])
    world = place(out, pos, yaw, roll=1.45 * fall)
    if not has_rifle:   # 튕겨 나간 소총
        u = t - (T_FALL + 0.15)
        S0, d0 = rifle_frame(T_FALL)
        rp = H0 + rot_y(yaw) @ (S0 + d0 * 0.5)
        fly = rp + side * (1.8 * min(u, 0.8)) + np.array([0, max(-1.45, 1.6 * u - 4.9 * u * u), 0.9 * min(u, 0.8)])
        spin = min(u, 0.8) * 7
        world += place(rifle_boxes(np.array([0, 0, -0.5]), np.array([0, 0, 1.0])), fly, yaw + spin, roll=spin * 0.3)
    return world


def bullet_pos(t):
    S, d = rifle_frame(T_FIRE)
    yaw = hunter_yaw(T_FIRE)
    muzzle = H0 + rot_y(yaw) @ (S + d * 1.18)
    hp, hv, *_ = hawk_state(T_PASS)
    side = np.cross(norm(hv), np.array([0, 1.0, 0]))
    target = hp - side * 0.9 + np.array([0, 0.3, 0])   # 피하는 쪽 반대로 0.9m 스침
    s = (t - T_FIRE) / (T_PASS - T_FIRE)
    return muzzle + (target - muzzle) * s, norm(target - muzzle), muzzle


def bullet_boxes(t, trail=True):
    if t < T_FIRE:
        return []
    p, d, muzzle = bullet_pos(t)
    yaw = math.atan2(d[0], d[2])
    pit = -math.asin(d[1])
    out = [Box(p, (0.03, 0.03, 0.09), (190, 150, 80), R=rot_y(yaw) @ rot_x(pit))]
    if trail:
        for k in range(1, 9):
            q = p - d * (0.35 * k)
            out.append(Box(q, (0.012, 0.012, 0.3), (236, 238, 242), R=rot_y(yaw) @ rot_x(pit)))
    if t < T_FIRE + 0.22:   # 총구 섬광
        k = 1 - (t - T_FIRE) / 0.22
        for j in range(5):
            off = d * (0.12 + 0.1 * j) + np.array([0, 0.02 * math.sin(j * 2.1), 0])
            sz = (0.22 - 0.03 * j) * k
            out.append(Box(muzzle + off, (sz, sz, sz), C_FLASH))
    return out


def feather_boxes(t, hp):
    if not 16.1 < t < 19.5:
        return []
    rnd = random.Random(5)
    out = []
    u = t - 16.1
    for _ in range(7):
        v = np.array([rnd.uniform(-1, 1), rnd.uniform(-0.3, 0.6), rnd.uniform(-1, 1)])
        q = hp + v * (0.3 + 0.35 * u) + np.array([0, -0.25 * u, 0])
        out.append(Box(q, (0.07, 0.008, 0.03), C_HAWK_L, R=rot_y(u * 3 + rnd.random() * 6) @ rot_z(u * 2)))
    return out


def snow_burst(t):
    if not T_FALL + 0.3 < t < T_FALL + 2.2:
        return []
    rnd = random.Random(int(t * FPS) * 7)
    u = (t - T_FALL - 0.3) / 1.9
    yaw = hunter_yaw(t)
    side = np.array([math.cos(yaw), 0, -math.sin(yaw)])
    c = H0 + side * -1.3
    out = []
    for _ in range(int(40 * (1 - u))):
        q = c + np.array([rnd.uniform(-1.4, 1.4), rnd.uniform(0, 1.2) * (1 - u) + 0.05, rnd.uniform(-1.2, 1.2)])
        s = rnd.uniform(0.08, 0.25)
        out.append(Box(q, (s, s, s), (244, 246, 250)))
    return out


# ---------------------------------------------------------------- 장면 (board.json 장면표와 같은 시간)
SHOTS = [
    (0.0, 4.5, "1", "매 위 부감 → 크레인 다운"),
    (4.5, 9.0, "2", "사냥꾼 어깨 너머 · 하늘의 매를 겨눔"),
    (9.0, 12.0, "3", "방아쇠 익스트림 클로즈업"),
    (12.0, 15.5, "4", "총구 섬광 · 불릿 캠"),
    (15.5, 19.5, "5", "매가 비틀어 피함 · 슬로모션"),
    (19.5, 24.0, "6", "날개 접고 급강하 → 역샷"),
    (24.0, 30.0, "7", "몸을 던져 피함 · 눈밭에 넘어짐"),
]


def shot_at(t):
    for i, (a, b, *_r) in enumerate(SHOTS):
        if a <= t < b:
            return i
    return len(SHOTS) - 1


def world_to(pos, yaw, local):
    return pos + rot_y(yaw) @ np.asarray(local, float)


def scene_time(t):
    """5번 장면은 슬로모션 — 그 안의 사건 시각(총알이 스치는 16.2초)을 늘려 보여 준다."""
    if 15.5 <= t < 19.5:
        return 15.5 + (t - 15.5) * 0.45 + 0.35   # 15.85 → 17.65
    return t


def build(t):
    i = shot_at(t)
    a, b = SHOTS[i][0], SHOTS[i][1]
    u = (t - a) / (b - a)
    st = scene_time(t)
    hp = hawk_state(st)[0]
    yaw = hunter_yaw(t)
    opt = {"wind": (0.0, 0.0), "finger": 0.0, "trail": True, "label_t": t}
    high = H0 + np.array([-3.0, 10.0, -7.0])
    shoulder = world_to(H0, yaw, (-1.25, 1.35, -4.2))
    if i == 0:      # 매 바로 위에서 따라가다 크레인 다운
        hv = hawk_state(st)[1]
        top = hp + np.array([0, 4.2, 0]) - hv * 1.6
        k = smooth((u - 0.5) / 0.5)
        pos = top * (1 - k) + high * k
        look = (hp + hv * 1.0) * (1 - k) + (H0 + np.array([0, 1.4, 0])) * k
        cam = Cam(pos, look, fov=60)
        opt["wind"] = (0.0, 0.8)
    elif i == 1:    # 크레인이 내려와 사냥꾼 등 뒤 낮은 곳 → 올려다보면 아래에 사냥꾼, 위 하늘에 매
        fwd = np.array([math.sin(yaw), 0, math.cos(yaw)])
        right = np.array([math.cos(yaw), 0, -math.sin(yaw)])
        low = H0 - fwd * 2.4 - right * 0.7 + np.array([0, 0.45, 0])
        e = math.radians(lerp(20, 41, smooth(u * 1.3)))
        k = smooth(u * 1.3)
        pos = high * (1 - k) + low * k + shake(t, 0.01)
        aim = low + fwd * math.cos(e) * 10 + np.array([0, math.sin(e) * 10, 0])
        look = (H0 + np.array([0, 1.4, 0])) * (1 - k) + aim * k
        cam = Cam(pos, look, fov=lerp(60, 72, k))
        opt["wind"] = (0.2, 0.3)
    elif i == 2:    # 방아쇠
        S, d = rifle_frame(t)
        trig = world_to(H0, yaw, S + d * 0.4 - np.array([0, 0.05, 0]))
        right = np.array([math.cos(yaw), 0, -math.sin(yaw)])
        upw = rot_y(yaw) @ norm(np.cross(d, np.array([1.0, 0, 0])))
        tg = trig - upw * 0.03
        pos = tg + right * lerp(0.85, 0.7, smooth(u)) - upw * 0.05
        cam = Cam(pos, tg, fov=44)
        opt["finger"] = smooth((t - 10.6) / 1.0)
        opt["wind"] = (0.1, 0.2)
        opt["closeup"] = True
    elif i == 3:    # 총알 뒤를 따라감
        bp, bd, muzzle = bullet_pos(max(t, T_FIRE))
        if t < T_FIRE:
            bp = muzzle
        pos = bp - bd * 1.4 + np.array([0, 0.25, 0]) + shake(t, 0.02 if t < T_FIRE + 0.4 else 0.005)
        cam = Cam(pos, bp + bd * 12, fov=50)
        opt["trail"] = True
        opt["wind"] = (0.0, -1.6)
    elif i == 4:    # 매 옆에서 반 바퀴 · 슬로모션
        ang = lerp(-0.4, math.pi * 0.85, smooth(u))
        pos = hp + np.array([4.2 * math.cos(ang), 0.6, 4.2 * math.sin(ang)])
        cam = Cam(pos, hp, fov=40)
        opt["wind"] = (0.05, 0.1)
        opt["slow"] = True
    elif i == 5:    # 매 등 뒤에서 함께 내리꽂음 → 마지막 1초 역샷
        hv = hawk_state(st)[1]
        if t < 23.0:
            pos = hp - hv * 3.2 + np.array([0, 0.9, 0])
            cam = Cam(pos, hp + hv * 6, fov=56)
            opt["wind"] = (0.0, -2.2)
        else:
            pos = H0 + np.array([0.7, 0.45, 0.9])
            cam = Cam(pos, hp, fov=40, roll=0.05)
            opt["wind"] = (0.3, 0.5)
    else:           # 눈높이 미디엄 와이드, 넘어짐 → 솟는 매를 따라 틸트 업 → 고정
        right = np.array([math.cos(yaw), 0, -math.sin(yaw)])
        fwd = np.array([math.sin(yaw), 0, math.cos(yaw)])
        pos = H0 - right * 5.5 + fwd * 3.0 + np.array([0, 1.5, 0])
        if T_FALL < t < T_FALL + 1.1:
            pos = pos + shake(t, 0.06, 1.3)
        base = H0 + np.array([0, 0.9, 0]) - right * 0.5
        k = smooth((t - 25.4) / 1.6)
        hold = hawk_state(min(t, 27.6))[0]
        look = base * (1 - k) + hold * k
        cam = Cam(pos, look, fov=50)
        opt["wind"] = (0.2, 0.0)
    return cam, st, opt


def draw_ground(R, cam):
    c = cam.pos
    for gx in (-1, 0):
        for gz in (-1, 0):
            R.flat([(c[0] + gx * 500, 0, c[2] + gz * 500), (c[0] + (gx + 1) * 500, 0, c[2] + gz * 500),
                    (c[0] + (gx + 1) * 500, 0, c[2] + (gz + 1) * 500), (c[0] + gx * 500, 0, c[2] + (gz + 1) * 500)], A.GROUND)
    step = 4.0
    for s in np.arange(-20, 330, step):
        x1, z1, h1 = A.path_point(s)
        if (x1 - c[0]) ** 2 + (z1 - c[2]) ** 2 > 260 ** 2:
            continue
        x2, z2, h2 = A.path_point(s + step)
        for off, w, col in ((0, 3.2, A.ROAD), (-1.0, 0.35, (176, 180, 188)), (1.0, 0.35, (176, 180, 188))):
            p = []
            for (x, z, h), sg in (((x1, z1, h1), -1), ((x2, z2, h2), -1), ((x2, z2, h2), 1), ((x1, z1, h1), 1)):
                lo = off + sg * w
                p.append((x + lo * math.cos(h), 0.01, z - lo * math.sin(h)))
            R.flat(p, col)


def render_frame(R, snow, trees, t, font, small, label=True):
    cam, st, opt = build(t)
    R.begin(cam)
    draw_ground(R, cam)
    for b in A.tree_boxes(trees, cam.pos, 150 if cam.pos[1] < 15 else 220):
        R.box(b)
    for b in (closeup_boxes(t, opt["finger"]) if opt.get("closeup") else hunter_boxes(st if not opt.get("slow") else t, opt["finger"])):
        R.box(b)
    hb, hp = hawk_boxes(st)
    for b in hb + feather_boxes(st, hp) + snow_burst(st):
        R.box(b)
    if T_FIRE <= st <= T_PASS + 1.2:
        for b in bullet_boxes(st, opt["trail"]):
            R.box(b)
    R.flush()
    img = R.img
    W, H = R.W, R.H
    d = ImageDraw.Draw(img)
    snow.draw(img, t * (0.35 if opt.get("slow") else 1.0), opt["wind"], streak=0.5 if opt.get("slow") else 1.2)
    bar = int(H * 0.06)
    d.rectangle([0, 0, W, bar], fill=(0, 0, 0))
    d.rectangle([0, H - bar, W, H], fill=(0, 0, 0))
    if label:
        i = shot_at(t)
        a, b, n, txt = SHOTS[i]
        d.text((int(W * 0.015), int(bar * 0.18)), f"S{n}  {txt}", font=font, fill=(255, 220, 120))
        d.text((W - int(W * 0.015), int(bar * 0.18)), f"{t:05.2f}s / 30.00", font=font, fill=(230, 230, 230), anchor="ra")
        d.text((int(W * 0.015), H - bar + int(bar * 0.22)), "BLOCKOUT ANIMATIC · 덩어리 모션 (최종 영상 아님)", font=small, fill=(170, 170, 170))
        d.rectangle([W - int(W * 0.25), H - int(bar * 0.6), W - int(W * 0.25) + int(W * 0.23 * (t - a) / (b - a)), H - int(bar * 0.4)], fill=(255, 220, 120))
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--stills", action="store_true")
    ap.add_argument("--at", type=float, help="이 시각 한 장만 _tmp_still.png")
    a = ap.parse_args()
    W, H = (640, 360) if a.draft else (1280, 720)
    R = Renderer(W, H)
    snow = Snow(W, H, n=260 if a.draft else 420)
    trees = A.make_trees()
    font, small = A.load_font(int(H * 0.03)), A.load_font(int(H * 0.022))

    if a.at is not None:
        render_frame(R, snow, trees, a.at, font, small).save(HERE / "_tmp_still.png")
        print(HERE / "_tmp_still.png")
        return
    if a.stills:
        out = HERE / "blockout"
        out.mkdir(exist_ok=True)
        bj = HERE / "board.json"
        board = json.loads(bj.read_text(encoding="utf-8"))
        picks = [2.0, 7.6, 11.2, 13.2, 17.0, 21.5, 25.2]
        sheet = Image.new("RGB", (W // 2 * 4, H // 2 * 2), (0, 0, 0))
        for k, tt in enumerate(picks):
            im = render_frame(R, snow, trees, tt, font, small)
            fp = out / f"scene{k + 1}.png"
            im.save(fp)
            sheet.paste(im.resize((W // 2, H // 2)), ((k % 4) * W // 2, (k // 4) * H // 2))
            for sc in board["scenes"]:
                if sc["n"] == k + 1:
                    sc["blockout"] = f"boards/{HERE.name}/blockout/{fp.name}"
        sheet.save(out / "contact_sheet.png")
        bj.write_text(json.dumps(board, ensure_ascii=False, indent=2), encoding="utf-8")
        print(out)
        return

    import imageio_ffmpeg
    dst = HERE / ("animatic_draft.mp4" if a.draft else "animatic.mp4")
    wr = imageio_ffmpeg.write_frames(str(dst), (W, H), fps=FPS, codec="libx264", pix_fmt_out="yuv420p",
                                     output_params=["-crf", "20", "-preset", "medium"], macro_block_size=8)
    wr.send(None)
    for f in range(int(DUR * FPS)):
        t = f / FPS
        wr.send(np.asarray(render_frame(R, snow, trees, t, font, small)).tobytes())
        if f % 48 == 0:
            print(f"{t:5.1f}s", flush=True, file=sys.stderr)
    wr.close()
    print(dst)


if __name__ == "__main__":
    main()
