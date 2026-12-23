import os
import json
import cv2
import math
import array
import random
import pygame
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

# --- 1. KHỞI TẠO HỆ THỐNG ÂM THANH & HIỂN THỊ ĐA CHẾ ĐỘ (WINDOWED / FULLSCREEN) ---
pygame.mixer.pre_init(22050, -16, 1, 512)
pygame.init()
pygame.mixer.set_num_channels(12)
pygame.key.stop_text_input()

WIDTH, HEIGHT = 960, 680
SAVE_FILE = "save_data.json"

def load_save_data():
    default_data = {
        "bgm_enabled": True,
        "sfx_enabled": True,
        "fullscreen": False,
        "show_cam_preview": True,
        "head_sensitivity": 1.45,
        "blink_threshold": 0.52,
        "level_deaths": [0, 0, 0, 0],
        "best_clear_attempts": None
    }
    if os.path.exists(SAVE_FILE):
        try:
            with open(SAVE_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if "sound_enabled" in loaded and "bgm_enabled" not in loaded:
                    loaded["bgm_enabled"] = loaded["sound_enabled"]
                    loaded["sfx_enabled"] = loaded["sound_enabled"]
                default_data.update(loaded)
                if len(default_data["level_deaths"]) < 4:
                    default_data["level_deaths"] = [0, 0, 0, 0]
        except Exception:
            pass
    return default_data

save_data = load_save_data()

def persist_save_data():
    try:
        with open(SAVE_FILE, "w", encoding="utf-8") as f:
            json.dump(save_data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

is_fullscreen = save_data["fullscreen"]
show_cam_preview = save_data["show_cam_preview"]

def apply_display_mode(fullscreen_flag):
    flags = pygame.SCALED | (pygame.FULLSCREEN if fullscreen_flag else pygame.RESIZABLE)
    surf = pygame.display.set_mode((WIDTH, HEIGHT), flags)
    pygame.display.set_caption("Đề Tài 15: Nghi Thức Trấn Yểm Cổ Mộ")
    return surf

screen = apply_display_mode(is_fullscreen)
clock = pygame.time.Clock()

font_xs = pygame.font.SysFont("Segoe UI", 14, bold=True)
font_sm = pygame.font.SysFont("Segoe UI", 16, bold=True)
font_md = pygame.font.SysFont("Segoe UI", 20, bold=True)
font_lg = pygame.font.SysFont("Segoe UI", 32, bold=True)
font_xl = pygame.font.SysFont("Segoe UI", 40, bold=True)

SOUND_HARDWARE_OK = pygame.mixer.get_init() is not None
bgm_enabled = save_data["bgm_enabled"]
sfx_enabled = save_data["sfx_enabled"]
CUSTOM_BGM_LOADED = False

def make_tone(freq, duration_ms, volume=0.25, wave="sine", decay=True):
    if not SOUND_HARDWARE_OK:
        return None
    sample_rate = 22050
    n_samples = int(sample_rate * duration_ms / 1000)
    buf = array.array("h")
    for i in range(n_samples):
        t = i / sample_rate
        env = max(0.0, 1.0 - (i / n_samples)) if decay else 1.0
        if wave == "sine":
            val = math.sin(2 * math.pi * freq * t)
        elif wave == "noise":
            val = random.uniform(-1.0, 1.0)
        else:
            val = 1.0 if math.sin(2 * math.pi * freq * t) >= 0 else -1.0
        buf.append(int(val * 32767 * volume * env))
    return pygame.mixer.Sound(buffer=buf)

def make_footstep_sfx(is_sprint=False):
    if not SOUND_HARDWARE_OK:
        return None
    sample_rate = 22050
    duration_ms = 90 if is_sprint else 110
    n_samples = int(sample_rate * duration_ms / 1000)
    buf = array.array("h")
    vol = 0.65 if is_sprint else 0.38
    for i in range(n_samples):
        t = i / sample_rate
        prog = i / n_samples
        env = math.sin(min(1.0, prog * 6.0) * math.pi * 0.5) * max(0.0, 1.0 - prog) ** 1.4
        thud = math.sin(2 * math.pi * (120.0 - prog * 55.0) * t) * 0.70
        grit = random.uniform(-1.0, 1.0) * (0.65 if is_sprint else 0.40)
        val = max(-0.98, min(0.98, (thud + grit) * env))
        buf.append(int(val * 32767 * vol))
    return pygame.mixer.Sound(buffer=buf)

def make_breath_sfx(is_sprint=False):
    if not SOUND_HARDWARE_OK:
        return None
    sample_rate = 22050
    duration_ms = 420 if is_sprint else 750
    n_samples = int(sample_rate * duration_ms / 1000)
    buf = array.array("h")
    vol = 0.72 if is_sprint else 0.36
    lp = 0.0
    alpha = 0.34 if is_sprint else 0.18
    for i in range(n_samples):
        t = i / sample_rate
        prog = i / n_samples
        if is_sprint:
            # 2 nhịp hít - thở dồn dập rõ rệt khi chạy
            env = abs(math.sin(prog * math.pi * 2.0)) ** 1.1
        else:
            env = math.sin(prog * math.pi) ** 1.3
        white = random.uniform(-1.0, 1.0)
        lp = lp + alpha * (white - lp)
        throat = math.sin(2 * math.pi * (190.0 if is_sprint else 125.0) * t) * 0.18
        val = max(-0.98, min(0.98, (lp * 2.1 + throat) * env))
        buf.append(int(val * 32767 * vol))
    return pygame.mixer.Sound(buffer=buf)

def make_firefly_lamp_loop():
    """Tạo vòng lặp 4 giây tiếng lửa đèn dầu cháy lép bép + tiếng đom đóm đêm râm ran"""
    if not SOUND_HARDWARE_OK:
        return None
    sample_rate = 22050
    duration_sec = 4
    n_samples = sample_rate * duration_sec
    buf = array.array("h")
    rng = random.Random(2026)
    lp_fire = 0.0
    crackle_env = 0.0
    for i in range(n_samples):
        t = i / sample_rate
        w_noise = rng.uniform(-1.0, 1.0)
        lp_fire = lp_fire + 0.08 * (w_noise - lp_fire)
        flame_hum = lp_fire * 0.45 + math.sin(2 * math.pi * 62.0 * t) * 0.08

        if rng.random() < 0.0018:
            crackle_env = rng.uniform(0.45, 0.95)
        crackle = rng.uniform(-1.0, 1.0) * crackle_env
        crackle_env *= 0.94

        pulse_1 = max(0.0, math.sin(2 * math.pi * 1.25 * t)) ** 4
        pulse_2 = max(0.0, math.sin(2 * math.pi * 0.75 * t + 1.8)) ** 4
        firefly_chirp = (
            math.sin(2 * math.pi * (2450.0 + math.sin(t * 38.0) * 90.0) * t) * pulse_1 * 0.14
            + math.sin(2 * math.pi * (3120.0 + math.cos(t * 28.0) * 70.0) * t) * pulse_2 * 0.10
        )

        val = max(-0.95, min(0.95, flame_hum + crackle * 0.55 + firefly_chirp))
        buf.append(int(val * 32767 * 0.22))
    return pygame.mixer.Sound(buffer=buf)

def make_monster_encounter_scream(m_type):
    """Tiếng la đặc trưng khi chạm mặt từng loại quái vật"""
    if not SOUND_HARDWARE_OK:
        return None
    sample_rate = 22050
    duration_ms = 680
    n_samples = int(sample_rate * duration_ms / 1000)
    buf = array.array("h")
    for i in range(n_samples):
        t = i / sample_rate
        prog = i / n_samples
        env = min(1.0, prog * 14.0) * max(0.0, 1.0 - prog ** 1.5)
        noise = random.uniform(-1.0, 1.0)
        if m_type == 0:
            f = 760.0 - prog * 260.0 + math.sin(t * 55.0) * 65.0
            voice = math.sin(2 * math.pi * f * t) * 0.65 + noise * 0.30
        elif m_type == 2:
            f = 135.0 - prog * 35.0 + math.sin(t * 42.0) * 22.0
            saw = 1.0 if math.sin(2 * math.pi * f * t) >= 0 else -1.0
            voice = saw * 0.55 + math.sin(2 * math.pi * (f * 0.5) * t) * 0.45 + noise * 0.35
        else:
            f = 340.0 * math.exp(-prog * 1.2) + 120.0 + math.sin(t * 70.0) * 40.0
            sq = 1.0 if math.sin(2 * math.pi * f * t) >= 0 else -1.0
            voice = sq * 0.50 + noise * 0.45
        val = max(-0.96, min(0.96, voice * env))
        buf.append(int(val * 32767 * 0.46))
    return pygame.mixer.Sound(buffer=buf)

def make_statue_shatter_sfx():
    if not SOUND_HARDWARE_OK:
        return None
    sample_rate = 22050
    duration_ms = 950
    n_samples = int(sample_rate * duration_ms / 1000)
    buf = array.array("h")
    for i in range(n_samples):
        t = i / sample_rate
        env = math.exp(-t * 3.5)
        rumble = math.sin(2 * math.pi * (68.0 * math.exp(-t * 1.5)) * t) * 0.55
        crack = random.uniform(-1.0, 1.0) * (1.0 if int(t * 45) % 2 == 0 else 0.35) * 0.65
        chime = math.sin(2 * math.pi * 660.0 * t) * math.exp(-t * 4.0) * 0.3
        val = max(-0.95, min(0.95, (rumble + crack + chime) * env))
        buf.append(int(val * 32767 * 0.65))
    return pygame.mixer.Sound(buffer=buf)

def make_jumpscare_roar():
    if not SOUND_HARDWARE_OK:
        return None
    sample_rate = 22050
    duration_ms = 1250
    n_samples = int(sample_rate * duration_ms / 1000)
    buf = array.array("h")
    for i in range(n_samples):
        t = i / sample_rate
        if t < 0.22:
            hiss = random.uniform(-1.0, 1.0) * (t / 0.22) * 0.35
            sub = math.sin(2 * math.pi * 42.0 * t) * 0.4
            val = hiss + sub
        else:
            rt = t - 0.22
            prog = rt / 1.03
            shriek_f = 880.0 * math.exp(-rt * 2.4) + 115.0 + math.sin(rt * 65.0) * 45.0
            shriek = 1.0 if math.sin(2 * math.pi * shriek_f * rt) >= 0 else -1.0
            growl = math.sin(2 * math.pi * (52.0 + math.sin(rt * 55.0) * 16.0) * rt)
            noise = random.uniform(-1.0, 1.0)
            crunch = 1.0 if (0.32 <= rt <= 0.48 or 0.56 <= rt <= 0.68) else 0.0
            env = min(1.0, prog * 28.0) * max(0.0, 1.0 - (prog ** 2.2))
            val = (shriek * 0.45 + growl * 0.38 + noise * 0.36 + crunch * noise * 0.95) * env
        val = max(-0.98, min(0.98, val))
        buf.append(int(val * 32767 * 0.72))
    return pygame.mixer.Sound(buffer=buf)

def make_eastern_horror_bgm():
    if not SOUND_HARDWARE_OK:
        return None
    sample_rate = 22050
    duration_sec = 16
    n_samples = sample_rate * duration_sec
    buf = array.array("h")

    melody_notes = [
        440.00, 523.25, 587.33, 659.25,
        698.46, 659.25, 523.25, 493.88,
        440.00, 659.25, 587.33, 523.25,
        493.88, 523.25, 415.30, 440.00
    ]
    bass_notes = [110.00, 87.31, 146.83, 82.41]
    step_len = 1.0

    for i in range(n_samples):
        t = i / sample_rate
        step_idx = int(t // step_len) % len(melody_notes)
        note_t = t % step_len
        freq = melody_notes[step_idx]

        pluck_env = math.exp(-note_t * 2.4)
        tone_main = math.sin(2 * math.pi * freq * note_t)
        tone_overtone = 0.28 * math.sin(2 * math.pi * (freq * 2.0) * note_t) * math.exp(-note_t * 4.5)
        main_voice = (tone_main + tone_overtone) * pluck_env

        prev_idx = (step_idx - 1) % len(melody_notes)
        prev_t = note_t + step_len
        echo_voice = math.sin(2 * math.pi * melody_notes[prev_idx] * prev_t) * math.exp(-prev_t * 2.4) * 0.35

        bar_idx = (step_idx // 4) % len(bass_notes)
        bar_t = t % 4.0
        bass_voice = math.sin(2 * math.pi * bass_notes[bar_idx] * bar_t) * math.exp(-bar_t * 0.9) * 0.38

        val = (main_voice * 0.55 + echo_voice * 0.35 + bass_voice)
        val = max(-0.90, min(0.90, val))
        buf.append(int(val * 32767 * 0.24))

    return pygame.mixer.Sound(buffer=buf)

for bgm_file in ["assets/bgm_horror.mp3", "assets/bgm_horror.ogg", "assets/bgm_horror.wav"]:
    if SOUND_HARDWARE_OK and os.path.exists(bgm_file):
        pygame.mixer.music.load(bgm_file)
        pygame.mixer.music.set_volume(0.45)
        CUSTOM_BGM_LOADED = True
        break

SND_BGM = None if CUSTOM_BGM_LOADED else make_eastern_horror_bgm()
SND_FIREFLY_LAMP = make_firefly_lamp_loop()
SND_STEP_WALK = make_footstep_sfx(is_sprint=False)
SND_STEP_RUN = make_footstep_sfx(is_sprint=True)
SND_BREATH_CALM = make_breath_sfx(is_sprint=False)
SND_BREATH_PANT = make_breath_sfx(is_sprint=True)
SND_MONSTER_ROARS = [
    make_monster_encounter_scream(0),
    make_monster_encounter_scream(1),
    make_monster_encounter_scream(2),
]

SND_HEARTBEAT = make_tone(55, 145, volume=0.45, wave="sine", decay=True)
SND_FREEZE = make_tone(440, 100, volume=0.13, wave="sine", decay=True)
SND_KEY = make_tone(780, 200, volume=0.25, wave="sine", decay=True)
SND_TRAP = make_tone(175, 340, volume=0.42, wave="square", decay=True)
SND_SHATTER = make_statue_shatter_sfx()
SND_JUMPSCARE = make_jumpscare_roar()
SND_VICTORY = make_tone(587.33, 600, volume=0.32, wave="sine", decay=True)
SND_CLICK = make_tone(640, 60, volume=0.16, wave="sine", decay=True)
SND_TYPE = make_tone(520, 28, volume=0.07, wave="sine", decay=True)

bgm_channel = pygame.mixer.Channel(0) if SOUND_HARDWARE_OK else None
env_channel = pygame.mixer.Channel(1) if SOUND_HARDWARE_OK else None
breath_channel = pygame.mixer.Channel(2) if SOUND_HARDWARE_OK else None
footstep_channel = pygame.mixer.Channel(3) if SOUND_HARDWARE_OK else None

def play_sfx(snd):
    if sfx_enabled and snd is not None:
        snd.play()

def update_audio_channels(current_state, in_monster_zone=False, lamp_lit=True):
    """Tách biệt hoàn toàn Nhạc nền (Menu/Sảnh) và Âm thanh môi trường trong màn chơi"""
    if not SOUND_HARDWARE_OK:
        return

    should_play_bgm = bgm_enabled and (current_state not in ["PLAYING", "LOSE", "LEVEL_INTRO"])
    if CUSTOM_BGM_LOADED:
        if should_play_bgm:
            if not pygame.mixer.music.get_busy():
                pygame.mixer.music.play(loops=-1)
        else:
            if pygame.mixer.music.get_busy():
                pygame.mixer.music.stop()
    elif bgm_channel is not None and SND_BGM is not None:
        if should_play_bgm:
            if not bgm_channel.get_busy():
                bgm_channel.play(SND_BGM, loops=-1)
        else:
            if bgm_channel.get_busy():
                bgm_channel.stop()

    should_play_env = sfx_enabled and (current_state == "PLAYING") and (not in_monster_zone) and lamp_lit
    if env_channel is not None and SND_FIREFLY_LAMP is not None:
        if should_play_env:
            if not env_channel.get_busy():
                env_channel.play(SND_FIREFLY_LAMP, loops=-1)
        else:
            if env_channel.get_busy():
                env_channel.stop()

def draw_wrapped_text(surface, text, font, color, x, y, max_width, line_spacing=6, center=False):
    words = text.split(' ')
    lines = []
    current_line = ""
    for word in words:
        test_line = f"{current_line} {word}".strip()
        if font.size(test_line)[0] <= max_width:
            current_line = test_line
        else:
            if current_line:
                lines.append(current_line)
            current_line = word
    if current_line:
        lines.append(current_line)

    curr_y = y
    for line in lines:
        rendered = font.render(line, True, color)
        draw_x = (x - rendered.get_width() // 2) if center else x
        surface.blit(rendered, (draw_x, curr_y))
        curr_y += rendered.get_height() + line_spacing
    return curr_y

def draw_button(surface, rect, text, font, mouse_pos, accent_col=(245, 195, 85), bg_col=(24, 20, 24)):
    is_hover = rect.collidepoint(mouse_pos)
    fill_c = tuple(min(255, c + 16) for c in bg_col) if is_hover else bg_col
    border_c = accent_col if is_hover else (85, 72, 65)
    pygame.draw.rect(surface, fill_c, rect, border_radius=10)
    pygame.draw.rect(surface, border_c, rect, 2, border_radius=10)
    lbl = font.render(text, True, accent_col if is_hover else (230, 225, 220))
    surface.blit(lbl, (rect.centerx - lbl.get_width() // 2, rect.centery - lbl.get_height() // 2))
    return is_hover

# --- 2. NẠP HOẠT ẢNH SPRITE ---
def load_frames(prefix, count, size):
    frames = []
    for i in range(count):
        path = f"assets/{prefix}_{i}.png"
        if os.path.exists(path):
            img = pygame.image.load(path).convert_alpha()
            img = pygame.transform.smoothscale(img, size)
            frames.append(img)
    return frames

PLAYER_FRAMES = load_frames("player", 10, (42, 46))
MONSTER_SETS = [
    load_frames("monster_0", 4, (54, 46)),
    load_frames("monster_1", 4, (50, 58)),
    load_frames("monster_2", 4, (48, 60)),
]

def tint_frozen(surface):
    frozen_surf = surface.copy()
    frozen_surf.fill((110, 215, 255, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return frozen_surf

# --- 3. TẠO KẾT CẤU ĐỊA CUNG CỔ MỘ ĐỔ NÁT U ÁM ---
def build_ruined_environment(walls, seed_val):
    rng = random.Random(seed_val)
    floor_surf = pygame.Surface((WIDTH, HEIGHT))
    floor_surf.fill((11, 10, 12))

    tile = 48
    for gx in range(0, WIDTH, tile):
        for gy in range(0, HEIGHT, tile):
            shade = rng.randint(9, 16)
            pygame.draw.rect(floor_surf, (shade + 1, shade, shade + 2), (gx + 1, gy + 1, tile - 2, tile - 2))

    for _ in range(44):
        rx, ry = rng.randint(30, WIDTH - 30), rng.randint(30, HEIGHT - 30)
        rad = rng.randint(18, 55)
        stain = pygame.Surface((rad * 2, rad * 2), pygame.SRCALPHA)
        if rng.random() < 0.55:
            col = (20, 30, 20, rng.randint(40, 80))
        else:
            col = (48, 12, 14, rng.randint(38, 75))
        pygame.draw.circle(stain, col, (rad, rad), rad)
        floor_surf.blit(stain, (rx - rad, ry - rad))

    for _ in range(52):
        cx, cy = rng.randint(30, WIDTH - 30), rng.randint(30, HEIGHT - 30)
        pts = [(cx, cy)]
        for _ in range(rng.randint(3, 6)):
            cx += rng.randint(-18, 18)
            cy += rng.randint(-18, 18)
            pts.append((cx, cy))
        pygame.draw.lines(floor_surf, (4, 3, 5), False, pts, 1)

    for w in walls:
        for _ in range(7):
            dx = w.x + rng.randint(-14, w.width + 14)
            dy = w.y + rng.randint(-14, w.height + 14)
            if 20 < dx < WIDTH - 20 and 20 < dy < HEIGHT - 20:
                r_size = rng.randint(3, 7)
                r_pts = [
                    (dx, dy),
                    (dx + r_size, dy + rng.randint(-2, 3)),
                    (dx + rng.randint(1, r_size), dy + r_size),
                    (dx - rng.randint(1, 4), dy + rng.randint(1, r_size))
                ]
                pygame.draw.polygon(floor_surf, (32, 30, 35), r_pts)
                pygame.draw.polygon(floor_surf, (14, 13, 16), r_pts, 1)

    wall_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    for w in walls:
        shadow_rect = pygame.Rect(w.x + 6, w.y + 7, w.width, w.height)
        pygame.draw.rect(wall_surf, (2, 2, 3, 215), shadow_rect)
        pygame.draw.rect(wall_surf, (29, 27, 32), w)

        for _ in range(max(2, (w.width * w.height) // 850)):
            px = w.x + rng.randint(2, max(3, w.width - 10))
            py = w.y + rng.randint(2, max(3, w.height - 10))
            pw = rng.randint(4, min(14, max(5, w.width - 2)))
            ph = rng.randint(4, min(14, max(5, w.height - 2)))
            pygame.draw.rect(wall_surf, (17, 16, 19), (px, py, pw, ph))

        for _ in range(max(2, (w.width + w.height) // 85)):
            sx = w.x + rng.randint(2, max(3, w.width - 2))
            sy = w.y + rng.randint(2, max(3, w.height - 2))
            ex = max(w.x, min(w.right, sx + rng.randint(-14, 14)))
            ey = max(w.y, min(w.bottom, sy + rng.randint(-14, 14)))
            pygame.draw.line(wall_surf, (9, 8, 11), (sx, sy), (ex, ey), 2)

        pygame.draw.rect(wall_surf, (52, 48, 58), w, 1)

        if w.width < WIDTH and w.height < HEIGHT:
            if w.height > w.width:
                for end_y, dir_y in [(w.top, -1), (w.bottom, 1)]:
                    for offset_x in [6, w.width - 6]:
                        if rng.random() < 0.75:
                            rx = w.x + offset_x
                            pygame.draw.line(wall_surf, (110, 48, 34), (rx, end_y), (rx + rng.randint(-3, 3), end_y + dir_y * rng.randint(6, 13)), 2)
            else:
                for end_x, dir_x in [(w.left, -1), (w.right, 1)]:
                    for offset_y in [6, w.height - 6]:
                        if rng.random() < 0.75:
                            ry = w.y + offset_y
                            pygame.draw.line(wall_surf, (110, 48, 34), (end_x, ry), (end_x + dir_x * rng.randint(6, 13), ry + rng.randint(-3, 3)), 2)

    return floor_surf, wall_surf

# --- 4. KHỞI TẠO MEDIAPIPE FACE LANDMARKER ---
with open('models/face_landmarker.task', 'rb') as f:
    model_data = f.read()

base_options = python.BaseOptions(model_asset_buffer=model_data)
options = vision.FaceLandmarkerOptions(
    base_options=base_options,
    running_mode=vision.RunningMode.VIDEO,
    num_faces=1,
    min_face_detection_confidence=0.5,
    min_tracking_confidence=0.5,
    output_face_blendshapes=True,
    output_facial_transformation_matrixes=True
)
detector = vision.FaceLandmarker.create_from_options(options)

def get_head_pose(matrix):
    rmat = matrix[:3, :3]
    sy = np.sqrt(rmat[0, 0] ** 2 + rmat[1, 0] ** 2)
    pitch = np.arctan2(rmat[2, 1], rmat[2, 2])
    yaw = np.arctan2(-rmat[2, 0], sy)
    return np.degrees(pitch), np.degrees(yaw)

def get_gaze_ratio(landmarks, w, h):
    l_outer = np.array([landmarks[33].x * w, landmarks[33].y * h])
    l_inner = np.array([landmarks[133].x * w, landmarks[133].y * h])
    l_iris = np.array([landmarks[468].x * w, landmarks[468].y * h])
    r_inner = np.array([landmarks[362].x * w, landmarks[362].y * h])
    r_outer = np.array([landmarks[263].x * w, landmarks[263].y * h])
    r_iris = np.array([landmarks[473].x * w, landmarks[473].y * h])
    l_ratio = np.linalg.norm(l_iris - l_outer) / (np.linalg.norm(l_inner - l_outer) + 1e-6)
    r_ratio = np.linalg.norm(r_iris - r_inner) / (np.linalg.norm(r_outer - r_inner) + 1e-6)
    return (l_ratio + r_ratio) / 2.0

# --- 5. NỘI DUNG CỐT TRUYỆN, ENDING CHỮ & TEASER CHƯƠNG II ---
INTRO_PAGES = [
    {
        "badge": "TRANG 1 / 3  —  CỐT TRUYỆN",
        "title": "DẤU VẾT ĐOÀN THÁM HIỂM MẤT TÍCH",
        "accent": (245, 195, 85),
        "paragraphs": [
            "Ba tuần trước, anh trai của Minh cùng 3 đồng nghiệp khảo cổ đã mất tích không dấu vết sau khi phát hiện lối vào dẫn xuống Địa Cung Trấn Yểm dưới chân núi cổ.",
            "Lần theo mảnh bản đồ da dê và chiếc ba lô rách để lại nơi cửa hang sập, Minh quyết định một mình mang theo báu vật gia truyền: ngọn ĐÈN DƯƠNG HỎA chế tác từ đồng cổ và dầu trầm.",
            "Cánh cửa đá sập xuống ngay sau lưng. Trong bóng tối đặc quánh mùi rêu mốc, thứ duy nhất giữ cho Minh còn sống là ngọn lửa Dương Hỏa và sự tỉnh táo của đôi mắt."
        ]
    },
    {
        "badge": "TRANG 2 / 3  —  BỐI CẢNH & LỜI NGUYỀN",
        "title": "BỨC TƯỢNG NGUYỀN RỦA Ở TẦNG B4",
        "accent": (110, 235, 255),
        "paragraphs": [
            "• Tầng B1 & B2 (Hành Lang Bia Đá & Mộ Thất): Khu vực canh gác của Vong Hồn và Lệ Quỷ khát máu. Tìm Ấn Khóa Đồng Cổ để mở cửa xuống sâu hơn.",
            "• Tầng B3 (Tế Đàn Huyết Tế): Lõi phong ấn cổ xưa khiến Đèn Dương Hỏa dễ quá nhiệt, canh giữ bởi 3 Ác Linh hung hãn.",
            "• Tầng B4 (Vực Thẳm Bức Tượng Nguyền Rủa): Nơi đặt Bức Tượng Quỷ giam giữ linh hồn anh trai Minh và các đồng nghiệp! Xé hết 3 lá bùa để phá vỡ bức tượng và giải lời nguyền!"
        ]
    },
    {
        "badge": "TRANG 3 / 3  —  HƯỚNG DẪN SINH TỒN",
        "title": "QUY TẮC ĐIỀU KHIỂN & TRẤN YỂM",
        "accent": (110, 255, 180),
        "paragraphs": [
            "• Xoay đầu nhẹ (trái / phải / lên / xuống) trước Webcam để điều khiển hướng chiếu Đèn Dương Hỏa quét qua các góc khuất và soi lộ Bẫy Ẩn.",
            "• Giữ 'Nhân Thần' (nhìn thẳng vào Lệ Quỷ nằm trong luồng sáng đèn) để TRẤN ÁP HÓA ĐÁ chúng. Tuyệt đối không chớp mắt khi quái ở gần!",
            "• [W A S D] Di chuyển  |  [SHIFT] Chạy nước rút  |  [SPACE] Nín thở giấu hơi người  |  [H] Ẩn/Hiện khung Cam  |  [F11] Toàn màn hình."
        ]
    }
]

ENDING_TEXT_PAGES = [
    {
        "chapter": "HỒI KẾT  •  PHÂN ĐOẠN 1 / 4",
        "title": "BỨC TƯỢNG NGUYỀN RỦA SỤP ĐỔ",
        "accent": (255, 205, 85),
        "lines": [
            "Minh giơ cao lá bùa nghi thức cuối cùng và xé toạc làm đôi giữa luồng sáng rực cháy của Đèn Dương Hỏa.",
            "Một tiếng nổ vang rền làm rung chuyển cả địa cung! Bức Tượng Quỷ bị nguyền rủa ở chính giữa đại sảnh nứt toác từng mảng rồi vỡ vụn thành cát bụi."
        ]
    },
    {
        "chapter": "HỒI KẾT  •  PHÂN ĐOẠN 2 / 4",
        "title": "LỜI NGUYỀN TAN BIẾN",
        "accent": (120, 235, 255),
        "lines": [
            "Từ đống đổ nát của bức tượng, từng làn khói đen hắc ám rút khỏi bốn con Lệ Quỷ đang gầm rú xung quanh.",
            "Trong ánh sáng ấm áp của Dương Hỏa, cả bốn bóng ma dần biến trở lại thành hình hài con người — chính là người anh trai của Minh cùng 3 đồng nghiệp khảo cổ đã mất tích!"
        ]
    },
    {
        "chapter": "HỒI KẾT  •  PHÂN ĐOẠN 3 / 4",
        "title": "CÁNH CỔNG THẾ GIỚI BÊN KIA",
        "accent": (255, 235, 140),
        "lines": [
            "Khi lời nguyền ngàn năm chấm dứt, bức tường đá khổng lồ phía cuối hang từ từ chuyển mình tách làm đôi.",
            "Một cánh cổng dẫn tới thế giới khác hiện ra rực rỡ! Những tia nắng vàng ấm áp lần đầu tiên chiếu rọi xuống đáy cổ mộ u tối."
        ]
    },
    {
        "chapter": "HỒI KẾT  •  PHÂN ĐOẠN 4 / 4",
        "title": "ĐOÀN TỤ & HÀNH TRÌNH MỚI",
        "accent": (110, 255, 185),
        "lines": [
            "Hai anh em Minh chạy lại ôm chầm lấy nhau trong luồng nắng rực rỡ sau bao ngày sinh tử.",
            "Cả đoàn thám hiểm cùng nhau bước qua cánh cổng ánh sáng sang thế giới bên kia — chính thức mở ra cốt truyện tiếp theo của Chương II..."
        ]
    }
]

FULL_STORY_SECTIONS = [
    ("I. ĐOÀN THÁM HIỂM & BỨC TƯỢNG NGUYỀN RỦA", "Khi tiến xuống đáy sâu Địa Cung Trấn Yểm, anh trai Minh và 3 đồng nghiệp khảo cổ đã vô tình chạm vào Bức Tượng Quỷ trấn giữ long mạch. Lời nguyền lập tức biến cả 4 người thành những Hộ Mộ Quỷ mất hết lý trí."),
    ("II. NGHI THỨC XÉ BÙA PHÁ TƯỢNG", "Bức Tượng Bị Nguyền Rủa được bảo vệ bởi 3 lá bùa hắc ám trấn giữ tại 3 góc của Tầng B4. Chỉ khi người mang Đèn Dương Hỏa thu thập và xé nát cả 3 lá bùa, bức tượng mới sụp đổ và trả lại nhân dạng cho 4 nhà thám hiểm."),
    ("III. CÁNH CỔNG THẾ GIỚI BÊN KIA", "Đằng sau bức tượng vỡ nát là một phong ấn cổ đại nối liền với một thế giới khác tràn ngập ánh nắng — nơi mở ra hành trình mới của hai anh em Minh trong Chương II.")
]

NEXT_UPDATE_TEASER_LINES = [
    "Ánh nắng vàng rực rỡ từ cánh cổng cổ đại chiếu rọi xuống đáy hầm mộ, xua tan lớp sương mù u ám ngàn năm...",
    "Hai anh em Minh cùng 3 đồng nghiệp thám hiểm bước qua ngưỡng cửa ánh sáng, đặt chân lên vùng đất kỳ bí ở thế giới bên kia — nơi những tàn tích cổ đại lơ lửng giữa tầng mây!",
    "TỪ PHÍA SAU CÁNH CỔNG VỪA KHÉP LẠI, MỘT GIỌNG NÓI CỔ XƯA VANG LÊN: 'Chào mừng những người phá giải Bức Tượng Nguyền Rủa... Hành trình tại Thánh Địa Ánh Sáng mới chỉ bắt đầu!'"
]

NEXT_UPDATE_FEATURES = [
    ("CHƯƠNG II: THÁNH ĐỊA THẾ GIỚI BÊN KIA (3 VÙNG ĐẤT MỚI)", "Rời khỏi cổ mộ u tối để khám phá vùng đất ngập tràn ánh sáng nhưng ẩn chứa những cạm bẫy ảo ảnh và cổ tự bí ẩn."),
    ("ĐỒNG HÀNH CÙNG ANH TRAI & ĐỘI THÁM HIỂM", "Phối hợp cùng người anh trai cầm la bàn cổ để giải mã các cơ quan phong thủy và mở khóa bí mật Đèn Dương Hỏa."),
    ("BOSS MỚI: THỦ HỘ THẦN QUANG & BÓNG TỐI", "Đối đầu với thực thể canh giữ ranh giới hai thế giới bằng cơ chế điều khiển ánh sáng phản chiếu qua Webcam.")
]

LOSE_ROASTS = [
    "Mới chớp mắt có một cái mà tà khí đã rút cạn dương khí của bạn rồi à?",
    "Đèn Dương Hỏa trên tay mà xoay chậm như người mộng du vậy Minh ơi!",
    "Chạy cạn hơi rồi thở hồng hộc ngay trước mặt Lệ Quỷ thế kia thì chịu rồi!",
    "Quên nín thở giấu hơi người sống nên chúng đánh hơi thấy ngay lập tức!",
    "Chưa kịp phá Bức Tượng Nguyền Rủa để cứu anh trai mà bạn đã tự nộp mạng rồi!",
    "Lại thêm một lần hồn phách lìa khỏi xác... Tập trung nhìn thẳng vào màn hình nào!"
]

WIN_ROASTS_OVER_2 = [
    "Phá vỡ Bức Tượng Nguyền Rủa rồi à? Mất tận {n} mạng thì anh trai bạn cũng phải thở phào đấy!",
    "Xé xong 3 lá bùa sau {n} lần... Chúc mừng, bạn là thầy pháp hệ 'lấy số lượng bù dương khí'!",
    "Chết đi sống lại {n} lần dưới cổ mộ, cuối cùng cũng cứu được cả đội thám hiểm!",
    "Bước qua cánh cổng thế giới mới rồi! Nhưng thành tích {n} lần tử nạn thì đừng kể với đồng nghiệp anh trai nhé!"
]

BORDER_WALLS = [
    pygame.Rect(0, 0, WIDTH, 20),
    pygame.Rect(0, HEIGHT - 20, WIDTH, 20),
    pygame.Rect(0, 0, 20, HEIGHT),
    pygame.Rect(WIDTH - 20, 0, 20, HEIGHT),
]

LEVELS = [
    {
        "title": "TẦNG 1: HÀNH LANG BIA ĐÁ (ĐỊA CUNG B1 - DỄ)",
        "desc": "1 Vong Hồn Canh Mộ | Lửa Dương Hỏa sáng rộng | Cửa mộ mở sẵn",
        "subtitle": "Lần theo dấu vết ba lô rách của anh trai. Tìm cửa sáng ở góc dưới phải.",
        "clue_texts": [],
        "trap_count": 0,
        "has_cursed_statue": False,
        "statue_pos": None,
        "light_range": 410,
        "light_spread": 27,
        "overheat_enabled": False,
        "player_start": [75.0, 85.0],
        "exit": pygame.Rect(WIDTH - 90, HEIGHT - 95, 50, 50),
        "keys": [],
        "walls": BORDER_WALLS + [
            pygame.Rect(170, 20, 22, 220),
            pygame.Rect(170, 350, 22, 210),
            pygame.Rect(340, 140, 220, 22),
            pygame.Rect(340, 140, 22, 260),
            pygame.Rect(340, 510, 280, 22),
            pygame.Rect(530, 270, 22, 262),
            pygame.Rect(700, 120, 22, 350),
        ],
        "monsters": [
            {"pos": [840.0, 100.0], "speed": 1.05, "type": 0, "patrol": [840.0, 540.0]}
        ]
    },
    {
        "title": "TẦNG 2: MỘ THẤT TRÙNG TANG (ĐỊA CUNG B2 - TRUNG BÌNH)",
        "desc": "2 Lệ Quỷ tuần tra | Cần 1 Ấn Khóa Đồng Cổ | Dương Hỏa suy yếu",
        "subtitle": "Tìm Ấn Khóa Đồng Cổ nằm cạnh bức thư anh trai ở góc dưới phải!",
        "clue_texts": [
            "THƯ ANH TRAI: 'Minh! Cả đội của anh bị Bức Tượng Quỷ ở tầng đáy nguyền rủa rồi...'"
        ],
        "trap_count": 0,
        "has_cursed_statue": False,
        "statue_pos": None,
        "light_range": 335,
        "light_spread": 22,
        "overheat_enabled": False,
        "player_start": [75.0, 590.0],
        "exit": pygame.Rect(WIDTH - 90, 55, 50, 50),
        "keys": [[860.0, 590.0]],
        "walls": BORDER_WALLS + [
            pygame.Rect(145, 130, 22, 530),
            pygame.Rect(145, 130, 220, 22),
            pygame.Rect(280, 260, 22, 270),
            pygame.Rect(280, 510, 250, 22),
            pygame.Rect(450, 120, 22, 280),
            pygame.Rect(450, 250, 210, 22),
            pygame.Rect(630, 380, 22, 280),
            pygame.Rect(750, 130, 22, 350),
        ],
        "monsters": [
            {"pos": [830.0, 220.0], "speed": 1.35, "type": 1, "patrol": [830.0, 540.0]},
            {"pos": [380.0, 80.0], "speed": 1.15, "type": 0, "patrol": [650.0, 80.0]}
        ]
    },
    {
        "title": "TẦNG 3: TẾ ĐÀN HUYẾT TẾ (ĐỊA CUNG B3 - KHÓ)",
        "desc": "3 Ác Linh canh gác | Cần 2 Ấn Trấn Yểm | Đèn Quá Nhiệt",
        "subtitle": "Giữ [SPACE] nín thở giấu hơi người! Thu thập đủ 2 Ấn Trấn Yểm.",
        "clue_texts": [
            "MẢNH BÙA CỔ 1: 'Bốn con quái vật canh giữ tầng đáy chính là 4 người trong đoàn thám hiểm!'",
            "MẢNH BÙA CỔ 2: 'Hãy xé hết 3 lá bùa quanh Bức Tượng Nguyền Rủa để giải thoát cho họ!'"
        ],
        "trap_count": 0,
        "has_cursed_statue": False,
        "statue_pos": None,
        "light_range": 295,
        "light_spread": 20,
        "overheat_enabled": True,
        "player_start": [480.0, 340.0],
        "exit": pygame.Rect(WIDTH - 85, HEIGHT - 85, 50, 50),
        "keys": [[80.0, 590.0], [860.0, 80.0]],
        "walls": BORDER_WALLS + [
            pygame.Rect(155, 115, 22, 185),
            pygame.Rect(155, 390, 22, 185),
            pygame.Rect(155, 115, 185, 22),
            pygame.Rect(155, 553, 185, 22),
            pygame.Rect(365, 225, 230, 22),
            pygame.Rect(365, 435, 230, 22),
            pygame.Rect(625, 115, 165, 22),
            pygame.Rect(768, 115, 22, 225),
            pygame.Rect(625, 435, 22, 225),
        ],
        "monsters": [
            {"pos": [75.0, 75.0], "speed": 1.22, "type": 0, "patrol": [75.0, 520.0]},
            {"pos": [865.0, 140.0], "speed": 1.32, "type": 2, "patrol": [865.0, 560.0]},
            {"pos": [220.0, 600.0], "speed": 1.38, "type": 1, "patrol": [560.0, 600.0]}
        ]
    },
    {
        "title": "TẦNG 4: BỨC TƯỢNG NGUYỀN RỦA (ĐỊA CUNG B4 - ĐỊA NGỤC)",
        "desc": "Bức Tượng Quỷ Trung Tâm | 4 Thám Hiểm Bị Nguyền | Xé 3 Lá Bùa Giải Cứu",
        "subtitle": "Xé hết 3 lá bùa để phá vỡ Bức Tượng Nguyền Rủa ở chính giữa và giải cứu anh trai!",
        "clue_texts": [
            "LÁ BÙA 1 ĐÃ XÉ: 'Một vòng phong ấn trên Bức Tượng Quỷ vừa nứt vỡ!'",
            "LÁ BÙA 2 ĐÃ XÉ: 'Chỉ còn 1 lá bùa cuối cùng để giải lời nguyền cho anh trai và đồng nghiệp!'",
            "LÁ BÙA CUỐI CÙNG ĐÃ XÉ: 'Bức Tượng Nguyền Rủa đang sụp đổ!'"
        ],
        "trap_count": 14,
        "has_cursed_statue": True,
        "statue_pos": [540.0, 315.0],
        "light_range": 270,
        "light_spread": 20,
        "overheat_enabled": True,
        "player_start": [75.0, 75.0],
        "exit": pygame.Rect(WIDTH - 85, HEIGHT - 85, 50, 50),
        "keys": [[865.0, 75.0], [75.0, 600.0], [540.0, 405.0]],
        "walls": BORDER_WALLS + [
            pygame.Rect(150, 20, 20, 195),
            pygame.Rect(150, 310, 20, 230),
            pygame.Rect(285, 135, 190, 20),
            pygame.Rect(285, 135, 20, 240),
            pygame.Rect(285, 495, 230, 20),
            pygame.Rect(465, 260, 20, 255),
            pygame.Rect(615, 110, 20, 250),
            pygame.Rect(615, 460, 210, 20),
            pygame.Rect(775, 185, 20, 295),
        ],
        "monsters": [
            {"pos": [865.0, 175.0], "speed": 1.65, "type": 2, "patrol": [865.0, 560.0]},
            {"pos": [220.0, 595.0], "speed": 1.60, "type": 1, "patrol": [580.0, 595.0]},
            {"pos": [545.0, 75.0],  "speed": 1.55, "type": 0, "patrol": [545.0, 210.0]},
            {"pos": [350.0, 420.0], "speed": 1.65, "type": 2, "patrol": [350.0, 200.0]}
        ]
    }
]

# --- 6. HÀM VẬT LÝ, BỨC TƯỢNG NGUYỀN RỦA, ENDING CHỮ & JUMPSCARE ---
def draw_cursed_statue(surface, pos, seals_left, tick):
    sx, sy = int(pos[0]), int(pos[1])
    pygame.draw.ellipse(surface, (28, 22, 30), (sx - 26, sy + 12, 52, 20))
    pygame.draw.ellipse(surface, (95, 35, 45), (sx - 26, sy + 12, 52, 20), 2)

    if seals_left > 0:
        aura_r = int(26 + seals_left * 7 + math.sin(tick * 0.14) * 4)
        aura = pygame.Surface((aura_r * 2 + 10, aura_r * 2 + 10), pygame.SRCALPHA)
        pygame.draw.circle(aura, (160, 15, 35, 35 + seals_left * 18), (aura_r + 5, aura_r + 5), aura_r)
        surface.blit(aura, (sx - aura_r - 5, sy - aura_r - 5))

    statue_poly = [
        (sx, sy - 34),
        (sx - 15, sy - 22),
        (sx - 18, sy + 2),
        (sx - 13, sy + 18),
        (sx + 13, sy + 18),
        (sx + 18, sy + 2),
        (sx + 15, sy - 22),
    ]
    pygame.draw.polygon(surface, (46, 40, 52), statue_poly)
    pygame.draw.polygon(surface, (115, 95, 120), statue_poly, 2)

    pygame.draw.lines(surface, (85, 70, 90), False, [(sx - 11, sy - 24), (sx - 20, sy - 36), (sx - 14, sy - 42)], 3)
    pygame.draw.lines(surface, (85, 70, 90), False, [(sx + 11, sy - 24), (sx + 20, sy - 36), (sx + 14, sy - 42)], 3)

    eye_c = (255, 45, 65) if seals_left > 0 else (110, 240, 255)
    pygame.draw.circle(surface, eye_c, (sx - 6, sy - 16), 2)
    pygame.draw.circle(surface, eye_c, (sx + 6, sy - 16), 2)

    for r_idx in range(seals_left):
        ring_rad = 22 + r_idx * 6
        pygame.draw.circle(surface, (235, 65, 80), (sx, sy - 4), ring_rad, 1)

def draw_text_ending_screen(surface, page_idx, char_count, tick):
    surface.fill((8, 7, 11))
    page = ENDING_TEXT_PAGES[page_idx]
    accent = page["accent"]

    glow = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    glow_alpha = 22 + page_idx * 10
    pygame.draw.circle(glow, (*accent, glow_alpha), (WIDTH // 2, HEIGHT // 2), 270)
    surface.blit(glow, (0, 0))

    box = pygame.Rect(85, 75, WIDTH - 170, HEIGHT - 175)
    pygame.draw.rect(surface, (15, 14, 19), box, border_radius=14)
    pygame.draw.rect(surface, accent, box, 2, border_radius=14)

    chap_lbl = font_sm.render(page["chapter"], True, accent)
    surface.blit(chap_lbl, (WIDTH // 2 - chap_lbl.get_width() // 2, 102))

    title_lbl = font_lg.render(page["title"], True, (245, 242, 236))
    surface.blit(title_lbl, (WIDTH // 2 - title_lbl.get_width() // 2, 138))
    pygame.draw.line(surface, (65, 60, 72), (130, 190), (WIDTH - 130, 190), 1)

    full_text = "\n\n".join(page["lines"])
    visible_text = full_text[:char_count]
    paragraphs = visible_text.split("\n\n")

    curr_y = 222
    for para in paragraphs:
        curr_y = draw_wrapped_text(surface, para, font_md, (228, 228, 235), 130, curr_y, WIDTH - 260, line_spacing=8, center=False)
        curr_y += 22

    for i in range(len(ENDING_TEXT_PAGES)):
        dot_c = accent if i == page_idx else (60, 58, 68)
        pygame.draw.circle(surface, dot_c, (WIDTH // 2 - 36 + i * 24, HEIGHT - 132), 5)

    is_done = char_count >= len(full_text)
    if is_done:
        hint = "[Bấm SPACE / ENTER hoặc Click chuột để tiếp tục  |  ESC: Bỏ qua]" if page_idx < len(ENDING_TEXT_PAGES) - 1 else "[Bấm SPACE / ENTER hoặc Click chuột để mở màn Tổng Kết]"
        hint_col = accent if (tick // 20) % 2 == 0 else (200, 200, 210)
    else:
        hint = "[Bấm SPACE hoặc Click chuột để hiện nhanh toàn bộ chữ]"
        hint_col = (155, 160, 175)

    hint_lbl = font_xs.render(hint, True, hint_col)
    surface.blit(hint_lbl, (WIDTH // 2 - hint_lbl.get_width() // 2, HEIGHT - 65))
    return is_done

def draw_clawed_hand(surface, wrist_pt, palm_pt, scale, side, tick):
    wx, wy = wrist_pt
    px, py = palm_pt
    arm_col = (26, 22, 24)
    bone_col = (58, 52, 50)
    claw_col = (195, 180, 165)

    pygame.draw.line(surface, arm_col, (wx, wy), (px, py), max(8, int(34 * scale)))
    pygame.draw.line(surface, bone_col, (wx, wy - 4), (px, py - 4), max(2, int(8 * scale)))
    pygame.draw.circle(surface, arm_col, (int(px), int(py)), max(10, int(28 * scale)))

    base_ang = math.atan2(py - wy, px - wx)
    for i in range(-2, 3):
        f_ang = base_ang + i * 0.26 + math.sin(tick * 0.45 + i) * 0.08
        knuckle_x = px + math.cos(f_ang) * (46 * scale)
        knuckle_y = py + math.sin(f_ang) * (46 * scale)
        curl_ang = f_ang + (0.55 if side < 0 else -0.55)
        tip_x = knuckle_x + math.cos(curl_ang) * (44 * scale)
        tip_y = knuckle_y + math.sin(curl_ang) * (44 * scale)

        pygame.draw.line(surface, bone_col, (px, py), (knuckle_x, knuckle_y), max(3, int(9 * scale)))
        pygame.draw.line(surface, claw_col, (knuckle_x, knuckle_y), (tip_x, tip_y), max(2, int(6 * scale)))

def draw_cinematic_jumpscare(surface, progress, monster_type, tick):
    if progress < 0.16:
        surface.fill((0, 0, 0))
        if progress > 0.11:
            cx, cy = WIDTH // 2, HEIGHT // 2 - 40
            eye_c = (110, 220, 255) if monster_type == 0 else ((255, 190, 40) if monster_type == 2 else (200, 15, 25))
            pygame.draw.circle(surface, eye_c, (cx - 48, cy), 4)
            pygame.draw.circle(surface, eye_c, (cx + 48, cy), 4)
            if monster_type == 2:
                pygame.draw.circle(surface, eye_c, (cx, cy - 34), 5)
        return

    p = (progress - 0.16) / 0.84
    cx, cy = WIDTH // 2, HEIGHT // 2
    shake_mag = int(34 * (1.0 - p * 0.35))
    shake_x = random.randint(-shake_mag, shake_mag)
    shake_y = random.randint(-shake_mag, shake_mag)

    if p < 0.12 and tick % 2 == 0:
        surface.fill((215, 225, 230) if monster_type != 2 else (255, 200, 140))
    elif p < 0.35 and tick % 3 == 0:
        flash_bg = (18, 35, 55) if monster_type == 0 else ((130, 18, 12) if monster_type == 2 else (110, 12, 18))
        surface.fill(flash_bg)
    else:
        surface.fill((6, 4, 8))

    rng_g = random.Random(tick * 131 + monster_type)
    for _ in range(30):
        gx = rng_g.randint(0, WIDTH)
        gy = rng_g.randint(0, HEIGHT)
        gw = rng_g.randint(2, 140)
        gh = rng_g.randint(1, 5)
        g_col = (90, 140, 165) if monster_type == 0 else ((190, 95, 25) if monster_type == 2 else (140, 12, 22))
        pygame.draw.rect(surface, g_col, (gx, gy, gw, gh))

    scale = min(1.48, 0.65 + p * 1.35)
    hx = cx + shake_x
    hy = cy - int(35 * scale) + shake_y

    if monster_type == 0:
        drop_y = int(-260 + min(1.0, p / 0.25) * 320) + shake_y
        hy = cy + drop_y

        pygame.draw.line(surface, (95, 78, 55), (hx - 14, 0), (hx - 10, hy - int(155 * scale)), max(6, int(14 * scale)))
        pygame.draw.line(surface, (65, 50, 35), (hx + 14, 0), (hx + 10, hy - int(155 * scale)), max(6, int(14 * scale)))
        pygame.draw.ellipse(surface, (85, 68, 45), (hx - int(65 * scale), hy - int(175 * scale), int(130 * scale), int(38 * scale)), 8)

        for i in range(42):
            tx = hx - int(155 * scale) + i * int(7.5 * scale)
            sway = math.sin(tick * 0.4 + i) * 16
            pygame.draw.line(surface, (10, 12, 16), (tx, hy - int(60 * scale)), (tx + sway, hy + int(290 * scale)), max(3, int(7 * scale)))

        inv_face = [
            (hx, hy - int(155 * scale)),
            (hx - int(105 * scale), hy - int(75 * scale)),
            (hx - int(130 * scale), hy + int(35 * scale)),
            (hx - int(95 * scale), hy + int(145 * scale)),
            (hx + int(95 * scale), hy + int(145 * scale)),
            (hx + int(130 * scale), hy + int(35 * scale)),
            (hx + int(105 * scale), hy - int(75 * scale)),
        ]
        pygame.draw.polygon(surface, (130, 148, 155), inv_face)
        pygame.draw.polygon(surface, (20, 28, 34), inv_face, 4)

        eye_y = hy + int(48 * scale)
        eye_dx = int(58 * scale)
        eye_r = int(30 * scale)
        for ex in [hx - eye_dx, hx + eye_dx]:
            pygame.draw.circle(surface, (15, 20, 25), (ex, eye_y), int(eye_r * 1.25))
            pygame.draw.circle(surface, (230, 240, 245), (ex, eye_y), eye_r)
            pygame.draw.circle(surface, (45, 70, 85), (ex + random.randint(-3, 3), eye_y - int(eye_r * 0.45)), int(eye_r * 0.35))
            pygame.draw.line(surface, (140, 10, 20), (ex, eye_y + eye_r), (ex + random.randint(-4, 4), eye_y + int(140 * scale)), max(3, int(6 * scale)))

        jaw_open = int(115 * scale * min(1.0, p / 0.3))
        mouth_y = hy - int(62 * scale)
        pygame.draw.ellipse(surface, (8, 4, 10), (hx - int(68 * scale), mouth_y - jaw_open // 2, int(136 * scale), jaw_open + 20))

        if p < 0.58 and PLAYER_FRAMES:
            vic_scale = max(0.25, 2.2 - p * 2.9)
            p_raw = PLAYER_FRAMES[(tick // 2) % len(PLAYER_FRAMES)]
            pw, ph = int(p_raw.get_width() * vic_scale), int(p_raw.get_height() * vic_scale)
            p_vic = pygame.transform.rotate(pygame.transform.smoothscale(p_raw, (pw, ph)), 180 + math.sin(tick) * 25)
            surface.blit(p_vic, (hx - pw // 2, mouth_y - ph // 2))

    elif monster_type == 2:
        for s_dir in [-1, 1]:
            horn_pts = [
                (hx + s_dir * int(95 * scale), hy - int(95 * scale)),
                (hx + s_dir * int(235 * scale), hy - int(245 * scale)),
                (hx + s_dir * int(265 * scale), hy - int(165 * scale)),
                (hx + s_dir * int(135 * scale), hy - int(35 * scale)),
            ]
            pygame.draw.polygon(surface, (115, 78, 32), horn_pts)
            pygame.draw.polygon(surface, (215, 165, 65), horn_pts, 3)

        demon_pts = [
            (hx, hy - int(195 * scale)),
            (hx - int(155 * scale), hy - int(115 * scale)),
            (hx - int(165 * scale), hy + int(25 * scale)),
            (hx - int(95 * scale), hy + int(185 * scale)),
            (hx + int(95 * scale), hy + int(185 * scale)),
            (hx + int(165 * scale), hy + int(25 * scale)),
            (hx + int(155 * scale), hy - int(115 * scale)),
        ]
        pygame.draw.polygon(surface, (58, 18, 22), demon_pts)
        pygame.draw.polygon(surface, (195, 55, 45), demon_pts, 5)

        eyes_3 = [
            (hx - int(72 * scale), hy - int(32 * scale), int(30 * scale)),
            (hx + int(72 * scale), hy - int(32 * scale), int(30 * scale)),
            (hx, hy - int(112 * scale), int(36 * scale)),
        ]
        for ex, ey, er in eyes_3:
            pygame.draw.circle(surface, (15, 0, 2), (ex, ey), int(er * 1.25))
            pygame.draw.circle(surface, (255, 165, 25), (ex, ey), er)
            pygame.draw.ellipse(surface, (10, 0, 0), (ex - max(3, er // 6), ey - int(er * 0.85), max(6, er // 3), int(er * 1.7)))

        jaw_open = int(210 * scale * (p / 0.35)) if p < 0.35 else int(210 * scale * (1.0 - min(1.0, (p - 0.35) / 0.15) * 0.9))
        mouth_y = hy + int(85 * scale)
        mouth_w = int(210 * scale)
        pygame.draw.ellipse(surface, (8, 0, 0), (hx - mouth_w // 2, mouth_y - jaw_open // 2 - 15, mouth_w, jaw_open + 35))

        if p < 0.55 and PLAYER_FRAMES:
            vic_scale = max(0.25, 2.3 - p * 3.0)
            p_raw = PLAYER_FRAMES[(tick // 2) % len(PLAYER_FRAMES)]
            pw, ph = int(p_raw.get_width() * vic_scale), int(p_raw.get_height() * vic_scale)
            surface.blit(pygame.transform.smoothscale(p_raw, (pw, ph)), (hx - pw // 2, mouth_y - ph // 2))

        for f_side in [-1, 1]:
            fx = hx + f_side * int(68 * scale)
            u_y = mouth_y - jaw_open // 2
            l_y = mouth_y + jaw_open // 2 + 12
            pygame.draw.polygon(surface, (240, 215, 150), [(fx - 16, u_y), (fx + 16, u_y), (fx - f_side * 12, u_y + int(78 * scale))])
            pygame.draw.polygon(surface, (240, 215, 150), [(fx - 16, l_y), (fx + 16, l_y), (fx - f_side * 12, l_y - int(78 * scale))])

    else:
        for i in range(36):
            ang = (i / 36.0) * math.pi * 2
            wiggle = math.sin(tick * 0.5 + i * 1.7) * 18
            rx1 = hx + math.cos(ang) * (135 * scale)
            ry1 = hy + math.sin(ang) * (155 * scale)
            rx2 = hx + math.cos(ang) * (275 * scale) + wiggle
            ry2 = hy + math.sin(ang) * (310 * scale) + abs(wiggle)
            pygame.draw.line(surface, (14, 11, 14), (rx1, ry1), (rx2, ry2), max(3, int(9 * scale)))

        skull_pts = [
            (hx, hy - int(185 * scale)),
            (hx - int(125 * scale), hy - int(135 * scale)),
            (hx - int(142 * scale), hy - int(25 * scale)),
            (hx - int(92 * scale), hy + int(55 * scale)),
            (hx - int(68 * scale), hy + int(175 * scale)),
            (hx, hy + int(205 * scale)),
            (hx + int(68 * scale), hy + int(175 * scale)),
            (hx + int(92 * scale), hy + int(55 * scale)),
            (hx + int(142 * scale), hy - int(25 * scale)),
            (hx + int(125 * scale), hy - int(135 * scale)),
        ]
        face_col = (145, 138, 132) if p < 0.14 else (92, 82, 80)
        pygame.draw.polygon(surface, face_col, skull_pts)
        pygame.draw.polygon(surface, (20, 14, 16), skull_pts, 5)

        eye_dx = int(68 * scale)
        eye_y = hy - int(42 * scale)
        eye_r = int(34 * scale)
        for ex in [hx - eye_dx, hx + eye_dx]:
            pygame.draw.circle(surface, (18, 10, 14), (ex, eye_y), int(eye_r * 1.32))
            pygame.draw.circle(surface, (225, 215, 205), (ex, eye_y), eye_r)
            for v in range(6):
                va = v * (math.pi / 3) + 0.3
                pygame.draw.line(surface, (190, 20, 30),
                                 (ex + int(math.cos(va) * eye_r * 0.45), eye_y + int(math.sin(va) * eye_r * 0.45)),
                                 (ex + int(math.cos(va) * eye_r * 0.95), eye_y + int(math.sin(va) * eye_r * 0.95)), 2)
            px_j = ex + random.randint(-4, 4)
            py_j = eye_y + random.randint(-4, 4)
            pygame.draw.circle(surface, (180, 15, 25), (px_j, py_j), max(4, int(eye_r * 0.26)))
            pygame.draw.circle(surface, (5, 0, 2), (px_j, py_j), max(2, int(eye_r * 0.14)))

        jaw_open = int(195 * scale * (p / 0.36)) if p < 0.36 else int(195 * scale * (1.0 - min(1.0, (p - 0.36) / 0.16) * 0.86))
        mouth_y = hy + int(78 * scale)
        mouth_w = int(175 * scale)
        mouth_poly = [
            (hx - mouth_w // 2, mouth_y - int(15 * scale)),
            (hx, mouth_y - jaw_open // 2 - int(18 * scale)),
            (hx + mouth_w // 2, mouth_y - int(15 * scale)),
            (hx + int(mouth_w * 0.42), mouth_y + jaw_open // 2 + int(22 * scale)),
            (hx, mouth_y + jaw_open // 2 + int(35 * scale)),
            (hx - int(mouth_w * 0.42), mouth_y + jaw_open // 2 + int(22 * scale)),
        ]
        pygame.draw.polygon(surface, (8, 0, 2), mouth_poly)
        pygame.draw.polygon(surface, (120, 12, 22), mouth_poly, 4)

        if p < 0.56 and PLAYER_FRAMES:
            vic_scale = max(0.25, 2.35 - p * 3.1)
            p_raw = PLAYER_FRAMES[(tick // 2) % len(PLAYER_FRAMES)]
            pw = int(p_raw.get_width() * vic_scale)
            ph = int(p_raw.get_height() * vic_scale)
            p_vic = pygame.transform.rotate(pygame.transform.smoothscale(p_raw, (pw, ph)), math.sin(tick * 1.1) * 35)
            vx = hx - pw // 2 + random.randint(-8, 8)
            vy = mouth_y - ph // 2 + 10
            surface.blit(p_vic, (vx, vy))

            grab_t = min(1.0, p / 0.34)
            left_palm = (int((vx + 10) * grab_t), int(HEIGHT - 80 - (HEIGHT - 80 - (vy + ph // 2)) * grab_t))
            right_palm = (int(WIDTH - (WIDTH - (vx + pw - 10)) * grab_t), int(HEIGHT - 80 - (HEIGHT - 80 - (vy + ph // 2)) * grab_t))
            draw_clawed_hand(surface, (-40, HEIGHT + 30), left_palm, scale * 0.9, -1, tick)
            draw_clawed_hand(surface, (WIDTH + 40, HEIGHT + 30), right_palm, scale * 0.9, 1, tick)

        rng_t = random.Random(42)
        num_teeth = 11
        for i in range(num_teeth):
            frac = (i + 0.5) / num_teeth
            tx = hx - int(mouth_w * 0.44) + int(frac * mouth_w * 0.88)
            arch_curve = math.sin(frac * math.pi)
            u_base = mouth_y - int((jaw_open * 0.45) * arch_curve) - 6
            l_base = mouth_y + int((jaw_open * 0.48) * arch_curve) + 14
            t_len_u = int((28 + rng_t.randint(0, 26)) * scale)
            t_len_l = int((26 + rng_t.randint(0, 24)) * scale)
            tilt = rng_t.randint(-7, 7)
            pygame.draw.polygon(surface, (205, 190, 155), [(tx - int(8 * scale), u_base), (tx + int(8 * scale), u_base), (tx + tilt, u_base + t_len_u)])
            pygame.draw.polygon(surface, (195, 180, 145), [(tx - int(7 * scale), l_base), (tx + int(7 * scale), l_base), (tx - tilt, l_base - t_len_l)])

    if p >= 0.38:
        blood_p = (p - 0.38) / 0.62
        splatter_alpha = min(245, int(blood_p * 340))
        blood_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        rng_b = random.Random(777 + monster_type)
        for _ in range(int(blood_p * 80)):
            bx = cx + rng_b.randint(-460, 460)
            by = cy + rng_b.randint(-320, 320)
            br = rng_b.randint(6, 48)
            pygame.draw.circle(blood_surf, (155, 6, 14, splatter_alpha), (bx, by), br)
            pygame.draw.line(blood_surf, (130, 4, 10, splatter_alpha), (bx, by), (bx, by + rng_b.randint(25, 110)), max(2, br // 4))
        pygame.draw.rect(blood_surf, (120, 3, 8, splatter_alpha), (0, 0, WIDTH, HEIGHT), int(40 + blood_p * 120))
        surface.blit(blood_surf, (0, 0))

def generate_random_traps(count, walls, player_start, exit_rect, keys_list, statue_pos=None):
    traps = []
    if count <= 0:
        return traps
    attempts_gen = 0
    while len(traps) < count and attempts_gen < 1500:
        attempts_gen += 1
        tx = random.uniform(55, WIDTH - 55)
        ty = random.uniform(55, HEIGHT - 55)
        trap_rect = pygame.Rect(tx - 16, ty - 16, 32, 32)

        if any(trap_rect.colliderect(w.inflate(14, 14)) for w in walls):
            continue
        if math.hypot(tx - player_start[0], ty - player_start[1]) < 95:
            continue
        if math.hypot(tx - exit_rect.centerx, ty - exit_rect.centery) < 85:
            continue
        if statue_pos and math.hypot(tx - statue_pos[0], ty - statue_pos[1]) < 65:
            continue
        if any(math.hypot(tx - k[0], ty - k[1]) < 55 for k in keys_list):
            continue
        if any(math.hypot(tx - t["pos"][0], ty - t["pos"][1]) < 65 for t in traps):
            continue

        traps.append({
            "pos": [tx, ty],
            "triggered": False,
            "revealed": False
        })
    return traps

def draw_hidden_trap(surface, trap, tick, disabled=False):
    tx, ty = int(trap["pos"][0]), int(trap["pos"][1])
    if disabled:
        pygame.draw.circle(surface, (85, 150, 120), (tx, ty), 13, 1)
        pygame.draw.line(surface, (85, 150, 120), (tx - 6, ty), (tx + 6, ty), 1)
        return
    if trap["triggered"]:
        pygame.draw.circle(surface, (140, 35, 45), (tx, ty), 15, 2)
        pygame.draw.line(surface, (140, 35, 45), (tx - 9, ty - 9), (tx + 9, ty + 9), 2)
        pygame.draw.line(surface, (140, 35, 45), (tx + 9, ty - 9), (tx - 9, ty + 9), 2)
    else:
        pulse = int(14 + math.sin(tick * 0.25) * 3)
        pygame.draw.circle(surface, (255, 55, 70), (tx, ty), pulse, 2)
        pygame.draw.circle(surface, (255, 140, 60), (tx, ty), 6, 1)
        for i in range(4):
            ang = tick * 0.08 + i * (math.pi / 2)
            x1 = int(tx + math.cos(ang) * 7)
            y1 = int(ty + math.sin(ang) * 7)
            x2 = int(tx + math.cos(ang) * 14)
            y2 = int(ty + math.sin(ang) * 14)
            pygame.draw.line(surface, (255, 75, 85), (x1, y1), (x2, y2), 2)

def move_with_collision(pos, dx, dy, radius, walls):
    hx, hy = False, False
    pos[0] += dx
    rx = pygame.Rect(pos[0] - radius, pos[1] - radius, radius * 2, radius * 2)
    for w in walls:
        if rx.colliderect(w):
            hx = True
            pos[0] = w.left - radius if dx > 0 else w.right + radius
    pos[1] += dy
    ry = pygame.Rect(pos[0] - radius, pos[1] - radius, radius * 2, radius * 2)
    for w in walls:
        if ry.colliderect(w):
            hy = True
            pos[1] = w.top - radius if dy > 0 else w.bottom + radius
    return hx, hy

def cast_ray_fast(origin, angle, max_dist, walls):
    ox, oy = origin
    ca, sa = math.cos(angle), math.sin(angle)
    for d in range(0, max_dist, 6):
        px, py = ox + ca * d, oy + sa * d
        for w in walls:
            if w.collidepoint(px, py):
                return (px, py)
    return (ox + ca * max_dist, oy + sa * max_dist)

def has_line_of_sight(p1, p2, walls):
    for w in walls:
        if w.clipline(p1, p2):
            return False
    return True

def draw_realistic_player(surface, pos, vel, aim_angle, tick, is_sprinting, holding_breath, exhausted, trapped_timer, light_on):
    x, y = int(pos[0]), int(pos[1])
    speed = math.hypot(vel[0], vel[1])

    if speed > 0.35 and not holding_breath:
        ring_r = int((tick * (4 if is_sprinting else 2)) % (68 if is_sprinting else 34))
        alpha_col = (185, 165, 130) if is_sprinting else (85, 78, 65)
        pygame.draw.circle(surface, alpha_col, (x, y), ring_r, 1)

    if holding_breath:
        pygame.draw.circle(surface, (110, 195, 220), (x, y), 18, 1)

    if trapped_timer > 0:
        pygame.draw.circle(surface, (255, 50, 70), (x, y), 20, 2)

    shadow = pygame.Surface((44, 24), pygame.SRCALPHA)
    pygame.draw.ellipse(shadow, (0, 0, 0, 185), (2, 4, 40, 16))
    surface.blit(shadow, (x - 22, y + 8))

    if holding_breath:
        breath_scale = 0.90
    elif exhausted:
        breath_scale = 1.0 + math.sin(tick * 0.32) * 0.08
    else:
        breath_scale = 1.0 + math.sin(tick * 0.08) * 0.03

    facing_left = math.cos(aim_angle) < 0

    if PLAYER_FRAMES:
        step_div = 3 if is_sprinting else 5
        frame_idx = (tick // step_div) % len(PLAYER_FRAMES) if speed > 0.2 else 0
        sprite = PLAYER_FRAMES[frame_idx]
        if facing_left:
            sprite = pygame.transform.flip(sprite, True, False)
        if breath_scale != 1.0:
            nw = max(10, int(sprite.get_width() * breath_scale))
            nh = max(10, int(sprite.get_height() * breath_scale))
            sprite = pygame.transform.smoothscale(sprite, (nw, nh))
        surface.blit(sprite, (x - sprite.get_width() // 2, y - sprite.get_height() // 2))
    else:
        pygame.draw.circle(surface, (180, 165, 140), (x, y), 11)

    ca, sa = math.cos(aim_angle), math.sin(aim_angle)
    hand_x = int(x + ca * 14)
    hand_y = int(y + sa * 14)
    tip_x = int(x + ca * 20)
    tip_y = int(y + sa * 20)
    pygame.draw.line(surface, (140, 105, 55), (hand_x, hand_y), (tip_x, tip_y), 4)
    if light_on:
        pygame.draw.circle(surface, (255, 220, 130), (tip_x, tip_y), 4)

def draw_realistic_monster(surface, m_obj, target_pos, tick, global_paused=False):
    mx, my = m_obj["pos"][0], m_obj["pos"][1]
    is_frozen = m_obj["frozen"] or global_paused
    is_alert = m_obj["alert"] and not global_paused
    m_type = m_obj["type"]

    jitter_x = random.randint(-2, 2) if (m_obj["frozen"] or is_alert) else 0
    jitter_y = random.randint(-2, 2) if (m_obj["frozen"] or is_alert) else 0
    x, y = int(mx + jitter_x), int(my + jitter_y)

    aura = pygame.Surface((96, 96), pygame.SRCALPHA)
    aura_col = (50, 150, 210, 55) if is_frozen else (8, 2, 5, 215)
    pygame.draw.circle(aura, aura_col, (48, 48), 38)
    pygame.draw.ellipse(aura, (0, 0, 0, 225), (16, 52, 64, 22))
    if not is_frozen:
        for t_i in range(6):
            ta = tick * 0.12 + t_i * (math.pi / 3)
            tx2 = int(48 + math.cos(ta) * 42)
            ty2 = int(48 + math.sin(ta) * 42)
            pygame.draw.line(aura, (12, 4, 8, 190), (48, 48), (tx2, ty2), 3)
    surface.blit(aura, (x - 48, y - 48))

    dx = target_pos[0] - mx
    dy = target_pos[1] - my
    ang_to_player = math.atan2(dy, dx)
    facing_left = dx < 0

    frames = MONSTER_SETS[m_type] if m_type < len(MONSTER_SETS) else []
    if frames:
        anim_speed = 4 if is_alert else 9
        frame_idx = 0 if is_frozen else (tick // anim_speed) % len(frames)
        sprite = frames[frame_idx]
        if facing_left:
            sprite = pygame.transform.flip(sprite, True, False)
        if is_frozen:
            sprite = tint_frozen(sprite)
        elif is_alert:
            alert_tint = sprite.copy()
            alert_tint.fill((220, 75, 85, 255), special_flags=pygame.BLEND_RGBA_MULT)
            sprite = alert_tint

        pulse = 1.0 + (math.sin(tick * 0.35) * 0.08 if (is_alert and not is_frozen) else 0.0)
        if pulse != 1.0:
            nw = int(sprite.get_width() * pulse)
            nh = int(sprite.get_height() * pulse)
            sprite = pygame.transform.smoothscale(sprite, (nw, nh))
        surface.blit(sprite, (x - sprite.get_width() // 2, y - sprite.get_height() // 2))
    else:
        body_col = (90, 185, 225) if is_frozen else ((85, 14, 22) if is_alert else (38, 30, 35))
        pygame.draw.circle(surface, body_col, (x, y), 17)

    ca, sa = math.cos(ang_to_player), math.sin(ang_to_player)
    perp_x, perp_y = -sa, ca
    eye_base_x = x + ca * 9
    eye_base_y = y + sa * 9 - 5
    eye1 = (int(eye_base_x + perp_x * 4), int(eye_base_y + perp_y * 4))
    eye2 = (int(eye_base_x - perp_x * 4), int(eye_base_y - perp_y * 4))

    eye_col = (180, 245, 255) if is_frozen else ((255, 25, 40) if is_alert else (210, 155, 65))
    pygame.draw.circle(surface, eye_col, eye1, 2)
    pygame.draw.circle(surface, eye_col, eye2, 2)
    if is_alert and not is_frozen:
        trail_x1 = int(eye1[0] - ca * 10)
        trail_y1 = int(eye1[1] - sa * 10)
        trail_x2 = int(eye2[0] - ca * 10)
        trail_y2 = int(eye2[1] - sa * 10)
        pygame.draw.line(surface, (220, 20, 35), eye1, (trail_x1, trail_y1), 2)
        pygame.draw.line(surface, (220, 20, 35), eye2, (trail_x2, trail_y2), 2)

    if is_frozen:
        pygame.draw.circle(surface, (140, 235, 255), (x, y), 24, 1)
        for i in range(4):
            a = (tick * 0.04) + i * (math.pi / 2)
            sx = int(x + math.cos(a) * 24)
            sy = int(y + math.sin(a) * 24)
            pygame.draw.line(surface, (210, 250, 255), (sx - 3, sy), (sx + 3, sy), 1)
            pygame.draw.line(surface, (210, 250, 255), (sx, sy - 3), (sx, sy + 3), 1)

def draw_seal_item(surface, pos, tick):
    x, y = int(pos[0]), int(pos[1] + math.sin(tick * 0.1) * 4)
    glow = int(14 + math.sin(tick * 0.12) * 3)
    pygame.draw.circle(surface, (180, 130, 40), (x, y), glow, 1)
    pygame.draw.rect(surface, (245, 195, 65), (x - 8, y - 8, 16, 16), 2)
    pygame.draw.circle(surface, (255, 235, 140), (x, y), 4)

LOBBY_EMBERS = [
    [random.uniform(0, WIDTH), random.uniform(0, HEIGHT), random.uniform(0.4, 1.4), random.uniform(-0.3, 0.3), random.randint(1, 3)]
    for _ in range(55)
]

def draw_animated_lobby_bg(surface, tick):
    surface.fill((9, 7, 10))
    pulse_r = int(210 + math.sin(tick * 0.05) * 22)
    glow_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    pygame.draw.circle(glow_surf, (135, 78, 25, 32), (WIDTH // 2, 230), pulse_r)
    pygame.draw.circle(glow_surf, (220, 145, 45, 24), (WIDTH // 2, 230), int(pulse_r * 0.6))
    surface.blit(glow_surf, (0, 0))

    arch_rect = pygame.Rect(WIDTH // 2 - 210, 45, 420, 420)
    pygame.draw.arc(surface, (42, 36, 44), arch_rect, 0, math.pi, 14)
    pygame.draw.line(surface, (36, 31, 38), (WIDTH // 2 - 203, 255), (WIDTH // 2 - 203, HEIGHT - 40), 12)
    pygame.draw.line(surface, (36, 31, 38), (WIDTH // 2 + 203, 255), (WIDTH // 2 + 203, HEIGHT - 40), 12)

    fog_surf = pygame.Surface((WIDTH, 160), pygame.SRCALPHA)
    for i in range(6):
        fx = int((tick * (0.4 + i * 0.12) + i * 190) % (WIDTH + 300)) - 150
        pygame.draw.ellipse(fog_surf, (38, 34, 44, 42), (fx, 30 + (i % 3) * 25, 320, 85))
    surface.blit(fog_surf, (0, HEIGHT - 150))

    for emb in LOBBY_EMBERS:
        emb[1] -= emb[2]
        emb[0] += emb[3] + math.sin(tick * 0.04 + emb[1] * 0.02) * 0.35
        if emb[1] < -10:
            emb[1] = HEIGHT + 10
            emb[0] = random.uniform(40, WIDTH - 40)
        col = (255, random.randint(155, 215), 75)
        pygame.draw.circle(surface, col, (int(emb[0]), int(emb[1])), emb[4])

    if PLAYER_FRAMES:
        p_idx = (tick // 8) % len(PLAYER_FRAMES)
        p_img = pygame.transform.smoothscale(PLAYER_FRAMES[p_idx], (54, 60))
        surface.blit(p_img, (135, HEIGHT - 165))
    if MONSTER_SETS[1]:
        m_idx = (tick // 10) % len(MONSTER_SETS[1])
        m_img = pygame.transform.flip(pygame.transform.smoothscale(MONSTER_SETS[1][m_idx], (64, 74)), True, False)
        surface.blit(m_img, (WIDTH - 205, HEIGHT - 175))

def draw_cam_hud(surface):
    if cam_preview_surf is None:
        return
    if show_cam_preview:
        cam_x, cam_y = WIDTH - 165, HEIGHT - 165
        surface.blit(cam_preview_surf, (cam_x, cam_y))
        border_c = (80, 240, 150) if face_detected else (255, 65, 85)
        pygame.draw.rect(surface, border_c, (cam_x - 2, cam_y - 2, 144, 109), 2)
        lbl = "FACE OK [H: Ẩn]" if face_detected else "NO FACE [H: Ẩn]"
        surface.blit(font_xs.render(lbl, True, border_c), (cam_x + 12, cam_y + 86))

        pygame.draw.rect(surface, (30, 32, 40), (cam_x - 2, cam_y + 112, 144, 10), border_radius=3)
        fill_w = int(min(1.0, current_blink_score) * 144)
        bar_c = (255, 65, 85) if is_blinking else (110, 225, 255)
        pygame.draw.rect(surface, bar_c, (cam_x - 2, cam_y + 112, fill_w, 10), border_radius=3)
        thresh_x = cam_x - 2 + int(blink_threshold * 144)
        pygame.draw.line(surface, (255, 215, 70), (thresh_x, cam_y + 110), (thresh_x, cam_y + 124), 2)
    else:
        pill_rect = pygame.Rect(WIDTH - 195, HEIGHT - 42, 168, 22)
        pygame.draw.rect(surface, (18, 20, 26), pill_rect, border_radius=5)
        dot_c = (80, 240, 150) if face_detected else (255, 65, 85)
        pygame.draw.circle(surface, dot_c, (pill_rect.x + 12, pill_rect.centery), 4)
        txt = "Cam: OK [H: Hiện]" if face_detected else "Cam: Lỗi [H: Hiện]"
        surface.blit(font_xs.render(txt, True, (200, 205, 215)), (pill_rect.x + 22, pill_rect.y + 2))

# --- 7. QUẢN LÝ TRẠNG THÁI, TRANG GIỚI THIỆU, SẢNH & WEBCAM ---
current_level_idx = 0
game_state = "INTRO_PAGES"
intro_page_idx = 0
intro_timer = 0
attempts = 1
level_deaths = save_data["level_deaths"]
current_roast = ""
light_heat = 0.0
light_overheated = False
stamina = 100.0
exhausted = False
breath_oxygen = 100.0
trapped_timer = 0

JUMPSCARE_TOTAL_FRAMES = 90
jumpscare_timer = 0
jumpscare_monster_type = 0
debug_js_cycle = 0

ending_page_idx = 0
ending_char_progress = 0.0
victory_timer = 0
teaser_timer = 0

demo_god_vision = False
debug_freeze_monsters = False
debug_disable_traps = False

menu_card_rects = []
active_clue_banner = ""
clue_banner_timer = 0
footprints = []
slime_trails = []
active_traps = []

DUST_PARTICLES = [
    [random.uniform(25, WIDTH - 25), random.uniform(25, HEIGHT - 25), random.uniform(-0.25, 0.25), random.uniform(-0.25, 0.25)]
    for _ in range(60)
]

current_floor_surf = None
current_wall_surf = None

def load_level(idx):
    global current_floor_surf, current_wall_surf, footprints, slime_trails, stamina, exhausted, breath_oxygen, trapped_timer, active_clue_banner, clue_banner_timer, active_traps
    lvl = LEVELS[idx]
    current_floor_surf, current_wall_surf = build_ruined_environment(lvl["walls"], seed_val=100 + idx * 37)
    footprints = []
    slime_trails = []
    stamina = 100.0
    exhausted = False
    breath_oxygen = 100.0
    trapped_timer = 0
    active_clue_banner = ""
    clue_banner_timer = 0
    p_pos = list(lvl["player_start"])
    p_vel = [0.0, 0.0]
    monsters = [
        {
            "pos": list(m["pos"]),
            "home": list(m["pos"]),
            "patrol": list(m["patrol"]),
            "to_patrol": True,
            "speed": m["speed"],
            "type": m["type"],
            "frozen": False,
            "visible": False,
            "alert": False
        }
        for m in lvl["monsters"]
    ]
    keys_left = [list(k) for k in lvl["keys"]]
    clues_left = list(lvl["clue_texts"])
    active_traps = generate_random_traps(lvl.get("trap_count", 0), lvl["walls"], p_pos, lvl["exit"], keys_left, lvl.get("statue_pos"))
    return p_pos, p_vel, monsters, keys_left, clues_left

player_pos, player_vel, monsters, active_keys, active_clues = load_level(0)

def start_specific_level(idx, reset_total_attempts=False):
    global current_level_idx, attempts, player_pos, player_vel, monsters, active_keys, active_clues, game_state, intro_timer, light_heat, light_overheated
    current_level_idx = idx
    if reset_total_attempts:
        attempts = 1
    light_heat = 0.0
    light_overheated = False
    player_pos, player_vel, monsters, active_keys, active_clues = load_level(idx)
    game_state = "LEVEL_INTRO"
    intro_timer = 115

def trigger_instant_jumpscare(m_type):
    global game_state, jumpscare_timer, jumpscare_monster_type, current_roast
    game_state = "LOSE"
    jumpscare_timer = JUMPSCARE_TOTAL_FRAMES
    jumpscare_monster_type = m_type
    current_roast = random.choice(LOSE_ROASTS)
    play_sfx(SND_JUMPSCARE)

def trigger_ending_sequence():
    global game_state, ending_page_idx, ending_char_progress, current_roast
    game_state = "ENDING_TEXT"
    ending_page_idx = 0
    ending_char_progress = 0.0
    play_sfx(SND_SHATTER)
    if save_data["best_clear_attempts"] is None or attempts < save_data["best_clear_attempts"]:
        save_data["best_clear_attempts"] = attempts
        persist_save_data()
    if attempts > 2:
        current_roast = random.choice(WIN_ROASTS_OVER_2).format(n=attempts)
    else:
        current_roast = f"Huyền thoại phá giải lời nguyền! Bạn giải cứu anh trai và cả đoàn thám hiểm chỉ sau {attempts} lần thử!"

def advance_text_ending():
    global ending_page_idx, ending_char_progress, game_state, victory_timer
    full_len = len("\n\n".join(ENDING_TEXT_PAGES[ending_page_idx]["lines"]))
    if int(ending_char_progress) < full_len:
        ending_char_progress = float(full_len)
        play_sfx(SND_CLICK)
    elif ending_page_idx < len(ENDING_TEXT_PAGES) - 1:
        ending_page_idx += 1
        ending_char_progress = 0.0
        play_sfx(SND_VICTORY)
    else:
        game_state = "WIN_ALL"
        victory_timer = 0
        play_sfx(SND_VICTORY)

def open_camera():
    c = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    if not c.isOpened():
        c = cv2.VideoCapture(0)
    c.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    c.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    return c

cap = open_camera()

timestamp_ms = 0
tick = 0
raw_yaw, raw_pitch = 0.0, 0.0
yaw_offset, pitch_offset = 0.0, 0.0
smooth_yaw, smooth_pitch = 0.0, 0.0
gaze_offset_x = 0.0
light_angle_rad = 0.0
is_looking_straight = True
is_blinking = False
current_blink_score = 0.0
face_detected = False
cam_preview_surf = None
screen_shake = 0
head_sensitivity = save_data["head_sensitivity"]
blink_threshold = save_data["blink_threshold"]
auto_calibrated = False
heartbeat_timer = 0
step_timer = 0
breath_timer = 0
was_sprinting = False

BTN_INTRO_PREV = pygame.Rect(110, HEIGHT - 105, 175, 44)
BTN_INTRO_NEXT = pygame.Rect(WIDTH - 285, HEIGHT - 105, 175, 44)
BTN_INTRO_SKIP = pygame.Rect(WIDTH // 2 - 110, HEIGHT - 105, 220, 44)

BTN_LOBBY_PLAY = pygame.Rect(WIDTH // 2 - 165, 225, 330, 56)
BTN_LOBBY_LEVELS = pygame.Rect(WIDTH // 2 - 165, 298, 330, 52)
BTN_LOBBY_LORE = pygame.Rect(WIDTH // 2 - 165, 366, 330, 52)
BTN_LOBBY_SETTINGS = pygame.Rect(WIDTH // 2 - 165, 434, 330, 52)

BTN_SET_DISPLAY = pygame.Rect(WIDTH // 2 + 30, 128, 215, 36)
BTN_SET_CAM_VIEW = pygame.Rect(WIDTH // 2 + 30, 174, 215, 36)
BTN_SET_BGM = pygame.Rect(WIDTH // 2 + 30, 220, 215, 36)
BTN_SET_SFX = pygame.Rect(WIDTH // 2 + 30, 266, 215, 36)
BTN_SENS_MINUS = pygame.Rect(WIDTH // 2 + 30, 314, 46, 36)
BTN_SENS_PLUS = pygame.Rect(WIDTH // 2 + 199, 314, 46, 36)
BTN_BLINK_MINUS = pygame.Rect(WIDTH // 2 + 30, 362, 46, 36)
BTN_BLINK_PLUS = pygame.Rect(WIDTH // 2 + 199, 362, 46, 36)
BTN_SET_CALIB = pygame.Rect(WIDTH // 2 - 155, 418, 310, 40)
BTN_BACK_LOBBY = pygame.Rect(WIDTH // 2 - 135, HEIGHT - 82, 270, 44)

BTN_WIN_TEASER = pygame.Rect(WIDTH // 2 - 205, 455, 410, 48)
BTN_WIN_REPLAY = pygame.Rect(WIDTH // 2 - 205, 515, 195, 42)
BTN_WIN_LOBBY = pygame.Rect(WIDTH // 2 + 10, 515, 195, 42)

BTN_TEASER_REPLAY = pygame.Rect(WIDTH // 2 - 215, HEIGHT - 66, 200, 42)
BTN_TEASER_LOBBY = pygame.Rect(WIDTH // 2 + 15, HEIGHT - 66, 200, 42)

running = True
while running:
    tick += 1
    mouse_pos = pygame.mouse.get_pos()

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if game_state == "INTRO_PAGES":
                if BTN_INTRO_PREV.collidepoint(event.pos) and intro_page_idx > 0:
                    play_sfx(SND_CLICK)
                    intro_page_idx -= 1
                elif BTN_INTRO_NEXT.collidepoint(event.pos):
                    play_sfx(SND_CLICK)
                    if intro_page_idx < len(INTRO_PAGES) - 1:
                        intro_page_idx += 1
                    else:
                        game_state = "LOBBY"
                elif BTN_INTRO_SKIP.collidepoint(event.pos):
                    play_sfx(SND_CLICK)
                    game_state = "LOBBY"

            elif game_state == "LOBBY":
                if BTN_LOBBY_PLAY.collidepoint(event.pos):
                    play_sfx(SND_CLICK)
                    yaw_offset, pitch_offset = raw_yaw, raw_pitch
                    start_specific_level(0, reset_total_attempts=True)
                elif BTN_LOBBY_LEVELS.collidepoint(event.pos):
                    play_sfx(SND_CLICK)
                    game_state = "LEVEL_SELECT"
                elif BTN_LOBBY_LORE.collidepoint(event.pos):
                    play_sfx(SND_CLICK)
                    game_state = "FULL_LORE"
                elif BTN_LOBBY_SETTINGS.collidepoint(event.pos):
                    play_sfx(SND_CLICK)
                    game_state = "SETTINGS"

            elif game_state == "LEVEL_SELECT":
                for idx, rect in enumerate(menu_card_rects):
                    if rect.collidepoint(event.pos):
                        play_sfx(SND_CLICK)
                        yaw_offset, pitch_offset = raw_yaw, raw_pitch
                        start_specific_level(idx, reset_total_attempts=True)
                if BTN_BACK_LOBBY.collidepoint(event.pos):
                    play_sfx(SND_CLICK)
                    game_state = "LOBBY"

            elif game_state == "FULL_LORE":
                if BTN_BACK_LOBBY.collidepoint(event.pos):
                    play_sfx(SND_CLICK)
                    game_state = "LOBBY"

            elif game_state == "SETTINGS":
                if BTN_SET_DISPLAY.collidepoint(event.pos):
                    is_fullscreen = not is_fullscreen
                    save_data["fullscreen"] = is_fullscreen
                    persist_save_data()
                    screen = apply_display_mode(is_fullscreen)
                    play_sfx(SND_CLICK)
                elif BTN_SET_CAM_VIEW.collidepoint(event.pos):
                    show_cam_preview = not show_cam_preview
                    save_data["show_cam_preview"] = show_cam_preview
                    persist_save_data()
                    play_sfx(SND_CLICK)
                elif BTN_SET_BGM.collidepoint(event.pos):
                    bgm_enabled = not bgm_enabled
                    save_data["bgm_enabled"] = bgm_enabled
                    persist_save_data()
                    play_sfx(SND_CLICK)
                elif BTN_SET_SFX.collidepoint(event.pos):
                    sfx_enabled = not sfx_enabled
                    save_data["sfx_enabled"] = sfx_enabled
                    persist_save_data()
                    play_sfx(SND_CLICK)
                elif BTN_SENS_MINUS.collidepoint(event.pos):
                    head_sensitivity = max(0.6, round(head_sensitivity - 0.15, 2))
                    save_data["head_sensitivity"] = head_sensitivity
                    persist_save_data()
                    play_sfx(SND_CLICK)
                elif BTN_SENS_PLUS.collidepoint(event.pos):
                    head_sensitivity = min(3.0, round(head_sensitivity + 0.15, 2))
                    save_data["head_sensitivity"] = head_sensitivity
                    persist_save_data()
                    play_sfx(SND_CLICK)
                elif BTN_BLINK_MINUS.collidepoint(event.pos):
                    blink_threshold = max(0.30, round(blink_threshold - 0.04, 2))
                    save_data["blink_threshold"] = blink_threshold
                    persist_save_data()
                    play_sfx(SND_CLICK)
                elif BTN_BLINK_PLUS.collidepoint(event.pos):
                    blink_threshold = min(0.85, round(blink_threshold + 0.04, 2))
                    save_data["blink_threshold"] = blink_threshold
                    persist_save_data()
                    play_sfx(SND_CLICK)
                elif BTN_SET_CALIB.collidepoint(event.pos):
                    yaw_offset, pitch_offset = raw_yaw, raw_pitch
                    play_sfx(SND_CLICK)
                elif BTN_BACK_LOBBY.collidepoint(event.pos):
                    play_sfx(SND_CLICK)
                    game_state = "LOBBY"

            elif game_state == "ENDING_TEXT":
                advance_text_ending()

            elif game_state == "WIN_ALL":
                if BTN_WIN_TEASER.collidepoint(event.pos):
                    play_sfx(SND_CLICK)
                    teaser_timer = 0
                    game_state = "CHAPTER_2_TEASER"
                elif BTN_WIN_REPLAY.collidepoint(event.pos):
                    play_sfx(SND_CLICK)
                    start_specific_level(0, reset_total_attempts=True)
                elif BTN_WIN_LOBBY.collidepoint(event.pos):
                    play_sfx(SND_CLICK)
                    game_state = "LOBBY"

            elif game_state == "CHAPTER_2_TEASER":
                if BTN_TEASER_REPLAY.collidepoint(event.pos):
                    play_sfx(SND_CLICK)
                    start_specific_level(0, reset_total_attempts=True)
                elif BTN_TEASER_LOBBY.collidepoint(event.pos):
                    play_sfx(SND_CLICK)
                    game_state = "LOBBY"

        if event.type == pygame.KEYDOWN:
            ch = event.unicode.lower() if hasattr(event, "unicode") else ""

            if event.key == pygame.K_F11:
                is_fullscreen = not is_fullscreen
                save_data["fullscreen"] = is_fullscreen
                persist_save_data()
                screen = apply_display_mode(is_fullscreen)
                play_sfx(SND_CLICK)

            if event.key in [pygame.K_h, pygame.K_TAB] or ch == 'h':
                show_cam_preview = not show_cam_preview
                save_data["show_cam_preview"] = show_cam_preview
                persist_save_data()
                play_sfx(SND_CLICK)

            if event.key == pygame.K_c or ch == 'c':
                yaw_offset, pitch_offset = raw_yaw, raw_pitch

            if event.key in [pygame.K_F1, pygame.K_v] or ch == 'v':
                demo_god_vision = not demo_god_vision
                play_sfx(SND_CLICK)

            if event.key in [pygame.K_F2, pygame.K_p] or ch == 'p':
                debug_freeze_monsters = not debug_freeze_monsters
                play_sfx(SND_CLICK)

            if event.key in [pygame.K_F3, pygame.K_t] or ch == 't':
                debug_disable_traps = not debug_disable_traps
                if debug_disable_traps:
                    trapped_timer = 0
                play_sfx(SND_CLICK)

            if event.key == pygame.K_F4:
                trigger_instant_jumpscare(debug_js_cycle % 3)
                debug_js_cycle += 1

            if event.key == pygame.K_F5:
                trigger_ending_sequence()

            if event.key == pygame.K_LEFTBRACKET or ch == '[':
                head_sensitivity = max(0.6, round(head_sensitivity - 0.15, 2))
                save_data["head_sensitivity"] = head_sensitivity
                persist_save_data()
            if event.key == pygame.K_RIGHTBRACKET or ch == ']':
                head_sensitivity = min(3.0, round(head_sensitivity + 0.15, 2))
                save_data["head_sensitivity"] = head_sensitivity
                persist_save_data()

            if event.key in [pygame.K_m, pygame.K_ESCAPE] or ch == 'm':
                if game_state in ["PLAYING", "LOSE", "WIN_ALL", "CHAPTER_2_TEASER", "LEVEL_SELECT", "FULL_LORE", "SETTINGS"]:
                    if jumpscare_timer == 0:
                        game_state = "LOBBY"

            elif game_state == "INTRO_PAGES":
                if event.key in [pygame.K_RIGHT, pygame.K_RETURN, pygame.K_KP_ENTER]:
                    play_sfx(SND_CLICK)
                    if intro_page_idx < len(INTRO_PAGES) - 1:
                        intro_page_idx += 1
                    else:
                        game_state = "LOBBY"
                elif event.key == pygame.K_LEFT and intro_page_idx > 0:
                    play_sfx(SND_CLICK)
                    intro_page_idx -= 1

            elif game_state == "LEVEL_SELECT":
                if event.key in [pygame.K_1, pygame.K_KP1] or ch == '1':
                    yaw_offset, pitch_offset = raw_yaw, raw_pitch
                    start_specific_level(0, reset_total_attempts=True)
                elif event.key in [pygame.K_2, pygame.K_KP2] or ch == '2':
                    yaw_offset, pitch_offset = raw_yaw, raw_pitch
                    start_specific_level(1, reset_total_attempts=True)
                elif event.key in [pygame.K_3, pygame.K_KP3] or ch == '3':
                    yaw_offset, pitch_offset = raw_yaw, raw_pitch
                    start_specific_level(2, reset_total_attempts=True)
                elif event.key in [pygame.K_4, pygame.K_KP4] or ch == '4':
                    yaw_offset, pitch_offset = raw_yaw, raw_pitch
                    start_specific_level(3, reset_total_attempts=True)

            elif game_state == "ENDING_TEXT":
                if event.key == pygame.K_ESCAPE:
                    game_state = "WIN_ALL"
                    victory_timer = 0
                    play_sfx(SND_VICTORY)
                elif event.key in [pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_RIGHT]:
                    advance_text_ending()

            elif game_state == "LOSE" and jumpscare_timer == 0 and (event.key == pygame.K_r or ch == 'r'):
                attempts += 1
                light_heat = 0.0
                light_overheated = False
                player_pos, player_vel, monsters, active_keys, active_clues = load_level(current_level_idx)
                game_state = "PLAYING"

            elif game_state == "WIN_ALL":
                if event.key == pygame.K_r or ch == 'r':
                    start_specific_level(0, reset_total_attempts=True)
                elif event.key in [pygame.K_n, pygame.K_RETURN, pygame.K_KP_ENTER] or ch == 'n':
                    teaser_timer = 0
                    game_state = "CHAPTER_2_TEASER"

            elif game_state == "CHAPTER_2_TEASER" and (event.key == pygame.K_r or ch == 'r'):
                start_specific_level(0, reset_total_attempts=True)

    if cap.isOpened():
        ret, frame = cap.read()
        if ret:
            frame = cv2.flip(frame, 1)
            fh, fw, _ = frame.shape
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            timestamp_ms += 16
            res = detector.detect_for_video(mp_img, timestamp_ms)

            if res.face_landmarks:
                face_detected = True
                lms = res.face_landmarks[0]
                raw_pitch, raw_yaw = get_head_pose(res.facial_transformation_matrixes[0])
                if not auto_calibrated:
                    yaw_offset, pitch_offset = raw_yaw, raw_pitch
                    auto_calibrated = True
                gaze_val = get_gaze_ratio(lms, fw, fh)
                gaze_offset_x = (gaze_val - 0.5) * 14.0
                is_looking_straight = (0.26 <= gaze_val <= 0.74)
                bs = {b.category_name: b.score for b in res.face_blendshapes[0]}
                current_blink_score = (bs.get('eyeBlinkLeft', 0) + bs.get('eyeBlinkRight', 0)) / 2.0
                is_blinking = current_blink_score > blink_threshold
            else:
                face_detected = False
                current_blink_score = 0.0
                is_blinking = False

            mini_rgb = cv2.resize(rgb, (140, 105))
            cam_preview_surf = pygame.surfarray.make_surface(np.transpose(mini_rgb, (1, 0, 2)))

    rel_yaw = ((raw_yaw - yaw_offset) + gaze_offset_x * 0.45) * head_sensitivity
    rel_pitch = (raw_pitch - pitch_offset) * (head_sensitivity * 1.65)

    smooth_yaw = smooth_yaw * 0.42 + rel_yaw * 0.58
    smooth_pitch = smooth_pitch * 0.42 + rel_pitch * 0.58

    if abs(smooth_yaw) > 2.3 or abs(smooth_pitch) > 2.3:
        desired = math.atan2(smooth_pitch, smooth_yaw)
        diff = (desired - light_angle_rad + math.pi) % (2 * math.pi) - math.pi
        light_angle_rad += diff * 0.42

    if game_state != "PLAYING":
        update_audio_channels(game_state, in_monster_zone=False, lamp_lit=False)

    if game_state == "INTRO_PAGES":
        screen.fill((10, 8, 10))
        page = INTRO_PAGES[intro_page_idx]
        box_rect = pygame.Rect(75, 45, WIDTH - 150, HEIGHT - 175)
        pygame.draw.rect(screen, (18, 15, 19), box_rect, border_radius=14)
        pygame.draw.rect(screen, page["accent"], box_rect, 2, border_radius=14)

        badge_surf = font_sm.render(page["badge"], True, page["accent"])
        screen.blit(badge_surf, (WIDTH // 2 - badge_surf.get_width() // 2, 70))

        title_surf = font_lg.render(page["title"], True, (245, 240, 235))
        screen.blit(title_surf, (WIDTH // 2 - title_surf.get_width() // 2, 106))
        pygame.draw.line(screen, (60, 52, 58), (120, 158), (WIDTH - 120, 158), 1)

        curr_y = 182
        for para in page["paragraphs"]:
            curr_y = draw_wrapped_text(screen, para, font_md, (215, 215, 222), 115, curr_y, WIDTH - 230, line_spacing=6, center=False)
            curr_y += 16

        for i in range(len(INTRO_PAGES)):
            dot_c = page["accent"] if i == intro_page_idx else (65, 60, 68)
            pygame.draw.circle(screen, dot_c, (WIDTH // 2 - 24 + i * 24, HEIGHT - 148), 5)

        if intro_page_idx > 0:
            draw_button(screen, BTN_INTRO_PREV, "< Trang trước", font_sm, mouse_pos, (180, 195, 215))
        draw_button(screen, BTN_INTRO_SKIP, "Bỏ qua vào Sảnh", font_sm, mouse_pos, (170, 170, 180))
        next_lbl = "Vào Sảnh Game >" if intro_page_idx == len(INTRO_PAGES) - 1 else "Trang tiếp theo >"
        draw_button(screen, BTN_INTRO_NEXT, next_lbl, font_sm, mouse_pos, page["accent"])

    elif game_state == "LOBBY":
        draw_animated_lobby_bg(screen, tick)

        title = font_xl.render("NGHI THỨC TRẤN YỂM CỔ MỘ", True, (245, 195, 85))
        sub = font_sm.render("ĐỊA CUNG TRẤN YỂM  •  HỆ THỐNG NHẬN DIỆN KHUÔN MẶT & ÁNH MẮT", True, (195, 190, 185))
        screen.blit(title, (WIDTH // 2 - title.get_width() // 2, 72))
        screen.blit(sub, (WIDTH // 2 - sub.get_width() // 2, 128))

        if save_data["best_clear_attempts"] is not None:
            rec_lbl = font_xs.render(f"Kỷ lục phá đảo cổ mộ: {save_data['best_clear_attempts']} lần thử", True, (110, 255, 180))
            screen.blit(rec_lbl, (WIDTH // 2 - rec_lbl.get_width() // 2, 162))

        draw_button(screen, BTN_LOBBY_PLAY, "BẮT ĐẦU NHẬP MỘ (TẦNG B1)", font_md, mouse_pos, (110, 255, 180), (20, 32, 26))
        draw_button(screen, BTN_LOBBY_LEVELS, "MÀN CHƠI (CHỌN TẦNG B1 - B4)", font_md, mouse_pos, (245, 195, 85))
        draw_button(screen, BTN_LOBBY_LORE, "CỐT TRUYỆN CỤ THỂ", font_md, mouse_pos, (120, 225, 255))
        draw_button(screen, BTN_LOBBY_SETTINGS, "CÀI ĐẶT (MÀN HÌNH, NHẠC & CAM)", font_md, mouse_pos, (220, 185, 255))

        draw_cam_hud(screen)

    elif game_state == "LEVEL_SELECT":
        draw_animated_lobby_bg(screen, tick)
        title = font_lg.render("CHỌN TẦNG ĐỊA CUNG THỬ THÁCH", True, (245, 195, 95))
        sub = font_sm.render("Bấm phím [1] - [4] hoặc Click chuột vào tầng mộ muốn chinh phục", True, (190, 185, 180))
        screen.blit(title, (WIDTH // 2 - title.get_width() // 2, 28))
        screen.blit(sub, (WIDTH // 2 - sub.get_width() // 2, 68))

        menu_card_rects = []
        diff_colors = [(85, 225, 145), (250, 195, 75), (255, 110, 75), (255, 50, 85)]

        for idx, lvl in enumerate(LEVELS):
            card_rect = pygame.Rect(110, 102 + idx * 118, WIDTH - 220, 104)
            menu_card_rects.append(card_rect)
            is_hover = card_rect.collidepoint(mouse_pos)

            bg_col = (30, 24, 28) if is_hover else (18, 15, 19)
            border_col = diff_colors[idx] if is_hover else (70, 58, 64)
            pygame.draw.rect(screen, bg_col, card_rect, border_radius=10)
            pygame.draw.rect(screen, border_col, card_rect, 2, border_radius=10)

            screen.blit(font_md.render(f"[{idx + 1}]  {lvl['title']}", True, diff_colors[idx]), (card_rect.x + 20, card_rect.y + 12))
            screen.blit(font_sm.render(lvl["desc"], True, (220, 215, 210)), (card_rect.x + 20, card_rect.y + 44))
            screen.blit(font_xs.render(f"Tổng số lần tử nạn đã lưu: {level_deaths[idx]} lần", True, (155, 150, 160)), (card_rect.x + 20, card_rect.y + 72))

        draw_button(screen, BTN_BACK_LOBBY, "Quay lại Sảnh Chính", font_sm, mouse_pos, (245, 195, 85))

    elif game_state == "FULL_LORE":
        draw_animated_lobby_bg(screen, tick)
        panel = pygame.Rect(75, 38, WIDTH - 150, HEIGHT - 155)
        pygame.draw.rect(screen, (16, 14, 18), panel, border_radius=12)
        pygame.draw.rect(screen, (120, 225, 255), panel, 2, border_radius=12)

        title = font_lg.render("HỒ SƠ CỐT TRUYỆN: ĐỊA CUNG TRẤN YỂM", True, (120, 225, 255))
        screen.blit(title, (WIDTH // 2 - title.get_width() // 2, 58))

        curr_y = 114
        for sec_title, sec_body in FULL_STORY_SECTIONS:
            screen.blit(font_md.render(sec_title, True, (245, 195, 85)), (105, curr_y))
            curr_y += 28
            curr_y = draw_wrapped_text(screen, sec_body, font_sm, (215, 215, 222), 105, curr_y, WIDTH - 210, line_spacing=5, center=False)
            curr_y += 16

        draw_button(screen, BTN_BACK_LOBBY, "Quay lại Sảnh Chính", font_sm, mouse_pos, (120, 225, 255))

    elif game_state == "SETTINGS":
        draw_animated_lobby_bg(screen, tick)
        panel = pygame.Rect(130, 48, WIDTH - 260, HEIGHT - 150)
        pygame.draw.rect(screen, (18, 15, 20), panel, border_radius=12)
        pygame.draw.rect(screen, (220, 185, 255), panel, 2, border_radius=12)

        title = font_lg.render("CÀI ĐẶT HỆ THỐNG (TỰ ĐỘNG LƯU)", True, (220, 185, 255))
        screen.blit(title, (WIDTH // 2 - title.get_width() // 2, 72))

        screen.blit(font_md.render("1. Chế độ hiển thị màn hình [F11]:", True, (230, 225, 220)), (165, 132))
        disp_txt = "TOÀN MÀN HÌNH" if is_fullscreen else "CỬA SỔ (WINDOWED)"
        disp_col = (110, 240, 255) if is_fullscreen else (245, 195, 85)
        draw_button(screen, BTN_SET_DISPLAY, disp_txt, font_sm, mouse_pos, disp_col)

        screen.blit(font_md.render("2. Khung hiển thị Webcam [H]:", True, (230, 225, 220)), (165, 178))
        cam_v_txt = "ĐANG HIỆN" if show_cam_preview else "ĐÃ ẨN (CHẠY NGẦM)"
        cam_v_col = (110, 255, 180) if show_cam_preview else (245, 195, 85)
        draw_button(screen, BTN_SET_CAM_VIEW, cam_v_txt, font_sm, mouse_pos, cam_v_col)

        screen.blit(font_md.render("3. Nhạc nền Sảnh & Menu:", True, (230, 225, 220)), (165, 224))
        bgm_txt = "ĐANG BẬT" if bgm_enabled else "ĐÃ TẮT"
        bgm_col = (110, 255, 180) if bgm_enabled else (255, 85, 95)
        draw_button(screen, BTN_SET_BGM, bgm_txt, font_sm, mouse_pos, bgm_col)

        screen.blit(font_md.render("4. Âm thanh trong Game (Bước chân/Thở):", True, (230, 225, 220)), (165, 270))
        sfx_txt = "ĐANG BẬT" if sfx_enabled else "ĐÃ TẮT"
        sfx_col = (110, 255, 180) if sfx_enabled else (255, 85, 95)
        draw_button(screen, BTN_SET_SFX, sfx_txt, font_sm, mouse_pos, sfx_col)

        screen.blit(font_md.render("5. Độ nhạy Camera (Xoay đầu):", True, (230, 225, 220)), (165, 318))
        draw_button(screen, BTN_SENS_MINUS, "-", font_md, mouse_pos, (245, 195, 85))
        sens_val_surf = font_md.render(f"{head_sensitivity:.2f}x", True, (110, 240, 255))
        screen.blit(sens_val_surf, (WIDTH // 2 + 138 - sens_val_surf.get_width() // 2, 318))
        draw_button(screen, BTN_SENS_PLUS, "+", font_md, mouse_pos, (245, 195, 85))

        screen.blit(font_md.render("6. Ngưỡng nhắm mắt tắt đèn:", True, (230, 225, 220)), (165, 366))
        draw_button(screen, BTN_BLINK_MINUS, "-", font_md, mouse_pos, (245, 195, 85))
        blink_val_surf = font_md.render(f"{blink_threshold:.2f}", True, (255, 185, 110))
        screen.blit(blink_val_surf, (WIDTH // 2 + 138 - blink_val_surf.get_width() // 2, 366))
        draw_button(screen, BTN_BLINK_PLUS, "+", font_md, mouse_pos, (245, 195, 85))

        draw_button(screen, BTN_SET_CALIB, "Căn Lại Tâm Khuôn Mặt Chuẩn [C]", font_sm, mouse_pos, (110, 240, 255))
        draw_button(screen, BTN_BACK_LOBBY, "Quay lại Sảnh Chính", font_sm, mouse_pos, (220, 185, 255))

    elif game_state == "ENDING_TEXT":
        full_len = len("\n\n".join(ENDING_TEXT_PAGES[ending_page_idx]["lines"]))
        if int(ending_char_progress) < full_len:
            prev_int = int(ending_char_progress)
            ending_char_progress += 0.9
            if int(ending_char_progress) > prev_int and int(ending_char_progress) % 3 == 0:
                play_sfx(SND_TYPE)
        draw_text_ending_screen(screen, ending_page_idx, int(ending_char_progress), tick)

    elif game_state == "CHAPTER_2_TEASER":
        teaser_timer += 1
        draw_animated_lobby_bg(screen, tick)

        blood_glow = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        pygame.draw.circle(blood_glow, (255, 195, 75, int(35 + math.sin(tick * 0.08) * 14)), (WIDTH // 2, 160), 260)
        screen.blit(blood_glow, (0, 0))

        panel = pygame.Rect(65, 20, WIDTH - 130, HEIGHT - 102)
        pygame.draw.rect(screen, (14, 12, 18, 240), panel, border_radius=14)
        pygame.draw.rect(screen, (110, 240, 255), panel, 2, border_radius=14)

        badge = font_sm.render("HỒI KẾT MỞ  •  HÉ LỘ BẢN CẬP NHẬT SẮP TỚI (VERSION 2.0)", True, (110, 240, 255))
        screen.blit(badge, (WIDTH // 2 - badge.get_width() // 2, 34))

        title = font_lg.render("CHƯƠNG II: THÁNH ĐỊA THẾ GIỚI BÊN KIA", True, (245, 195, 85))
        screen.blit(title, (WIDTH // 2 - title.get_width() // 2, 62))
        pygame.draw.line(screen, (70, 80, 95), (105, 104), (WIDTH - 105, 104), 1)

        curr_y = 114
        for line in NEXT_UPDATE_TEASER_LINES:
            curr_y = draw_wrapped_text(screen, line, font_sm, (225, 220, 225), 95, curr_y, WIDTH - 190, line_spacing=3, center=False)
            curr_y += 7

        pygame.draw.line(screen, (60, 50, 65), (105, curr_y + 2), (WIDTH - 105, curr_y + 2), 1)
        curr_y += 10

        sec_hdr = font_md.render("TÍNH NĂNG & CỐT TRUYỆN MỞ RỘNG TRONG BẢN CẬP NHẬT SAU:", True, (110, 240, 255))
        screen.blit(sec_hdr, (95, curr_y))
        curr_y += 26

        for f_title, f_desc in NEXT_UPDATE_FEATURES:
            screen.blit(font_sm.render(f"- {f_title}", True, (110, 255, 180)), (95, curr_y))
            curr_y += 20
            curr_y = draw_wrapped_text(screen, f_desc, font_xs, (195, 195, 205), 110, curr_y, WIDTH - 210, line_spacing=3, center=False)
            curr_y += 7

        draw_button(screen, BTN_TEASER_REPLAY, "Chơi lại Chương I [R]", font_sm, mouse_pos, (245, 195, 85))
        draw_button(screen, BTN_TEASER_LOBBY, "Về Sảnh Chính [M]", font_sm, mouse_pos, (110, 240, 255))

    elif game_state == "LEVEL_INTRO":
        screen.fill((7, 6, 8))
        lvl = LEVELS[current_level_idx]
        y_pos = draw_wrapped_text(screen, lvl["title"], font_lg, (245, 195, 95), WIDTH // 2, HEIGHT // 2 - 75, WIDTH - 120, center=True)
        y_pos = draw_wrapped_text(screen, lvl["subtitle"], font_md, (215, 215, 225), WIDTH // 2, y_pos + 12, WIDTH - 160, center=True)
        draw_wrapped_text(screen, f"Lần nhập mộ thứ: {attempts}", font_sm, (140, 220, 180), WIDTH // 2, y_pos + 18, WIDTH - 160, center=True)

        intro_timer -= 1
        if intro_timer <= 0:
            game_state = "PLAYING"

    elif game_state in ["PLAYING", "LOSE", "WIN_ALL"]:
        lvl = LEVELS[current_level_idx]
        walls = lvl["walls"]
        exit_rect = lvl["exit"]
        l_range = lvl["light_range"]
        l_spread = math.radians(lvl["light_spread"])
        has_statue = lvl.get("has_cursed_statue", False)
        statue_pos = lvl.get("statue_pos", None)

        min_monster_dist = 999
        any_frozen = False
        any_monster_alert = False
        is_sprinting = False
        holding_breath = False
        detect_radius = 175
        light_active = (not is_blinking) and (not light_overheated)

        if game_state == "PLAYING":
            keys = pygame.key.get_pressed()

            if trapped_timer > 0:
                trapped_timer -= 1

            if keys[pygame.K_SPACE] and breath_oxygen > 5.0:
                holding_breath = True
                breath_oxygen = max(0.0, breath_oxygen - 0.55)
            else:
                holding_breath = False
                breath_oxygen = min(100.0, breath_oxygen + 0.35)

            wants_sprint = (keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]) and not holding_breath and trapped_timer == 0
            if wants_sprint and not exhausted and stamina > 4.0:
                is_sprinting = True
                stamina = max(0.0, stamina - 0.65)
                if stamina <= 1.0:
                    exhausted = True
            else:
                stamina = min(100.0, stamina + (0.25 if exhausted else 0.42))
                if exhausted and stamina >= 35.0:
                    exhausted = False

            # Kích hoạt âm thanh ngay lập tức khoảnh khắc vừa nhấn giữ SHIFT chạy
            if is_sprinting and not was_sprinting:
                step_timer = 0
                breath_timer = 0
            was_sprinting = is_sprinting

            if env_channel is not None:
                env_channel.set_volume(0.35 if is_sprinting else 1.0)

            if trapped_timer > 0:
                accel = 0.14
            else:
                accel = 0.72 if is_sprinting else (0.28 if exhausted else 0.44)

            ax, ay = 0.0, 0.0
            if keys[pygame.K_w] or keys[pygame.K_UP]:
                ay -= accel
            if keys[pygame.K_s] or keys[pygame.K_DOWN]:
                ay += accel
            if keys[pygame.K_a] or keys[pygame.K_LEFT]:
                ax -= accel
            if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                ax += accel

            player_vel[0] = (player_vel[0] + ax) * 0.83
            player_vel[1] = (player_vel[1] + ay) * 0.83
            move_with_collision(player_pos, player_vel[0], player_vel[1], 12, walls)

            speed_now = math.hypot(player_vel[0], player_vel[1])
            if speed_now > 0.35:
                if tick % (8 if is_sprinting else 14) == 0:
                    footprints.append([player_pos[0], player_pos[1], 140])
                    if len(footprints) > 45:
                        footprints.pop(0)
                # Tiếng bước chân: chậm rãi lúc đi thường (26 frame), dồn dập lúc chạy (12 frame)
                step_timer -= 1
                if step_timer <= 0 and not holding_breath:
                    if sfx_enabled and footstep_channel is not None:
                        snd_step = SND_STEP_RUN if is_sprinting else SND_STEP_WALK
                        if snd_step is not None:
                            footstep_channel.play(snd_step)
                    step_timer = 12 if is_sprinting else 26
            else:
                step_timer = 0

            # Tiếng thở nhân vật: thở đều lúc đi bình thường, thở dồn dập lúc chạy hoặc kiệt sức
            if not holding_breath:
                breath_timer -= 1
                if breath_timer <= 0:
                    if sfx_enabled and breath_channel is not None:
                        if is_sprinting or exhausted:
                            if SND_BREATH_PANT is not None:
                                breath_channel.play(SND_BREATH_PANT)
                            breath_timer = 32
                        else:
                            if SND_BREATH_CALM is not None:
                                breath_channel.play(SND_BREATH_CALM)
                            breath_timer = 125
            else:
                if breath_channel is not None and breath_channel.get_busy():
                    breath_channel.stop()
                breath_timer = 10

            for tr in active_traps:
                tdx = tr["pos"][0] - player_pos[0]
                tdy = tr["pos"][1] - player_pos[1]
                tdist = math.hypot(tdx, tdy)
                tang = math.atan2(tdy, tdx)
                tdiff = (tang - light_angle_rad + math.pi) % (2 * math.pi) - math.pi

                in_beam = light_active and (abs(tdiff) < l_spread) and (tdist < l_range) and has_line_of_sight(player_pos, tr["pos"], walls)
                tr["revealed"] = in_beam

                if not debug_disable_traps and not tr["triggered"] and tdist < 18:
                    tr["triggered"] = True
                    tr["revealed"] = True
                    trapped_timer = 95
                    screen_shake = 12
                    play_sfx(SND_TRAP)
                    active_clue_banner = "GIẪM PHẢI BẪY BÙA ẨN! Bị trói chân & đánh động Lệ Quỷ gần đó!"
                    clue_banner_timer = 150
                    for m in monsters:
                        if math.hypot(m["pos"][0] - player_pos[0], m["pos"][1] - player_pos[1]) < 460:
                            if not m["alert"]:
                                play_sfx(SND_MONSTER_ROARS[m["type"] % len(SND_MONSTER_ROARS)])
                            m["alert"] = True

            for k_pos in active_keys[:]:
                if math.hypot(player_pos[0] - k_pos[0], player_pos[1] - k_pos[1]) < 24:
                    active_keys.remove(k_pos)
                    play_sfx(SND_KEY)
                    if active_clues:
                        active_clue_banner = active_clues.pop(0)
                        clue_banner_timer = 320

            detect_radius = 290 if is_sprinting else (75 if holding_breath else 175)

            for m in monsters:
                dx = m["pos"][0] - player_pos[0]
                dy = m["pos"][1] - player_pos[1]
                dist = math.hypot(dx, dy)
                min_monster_dist = min(min_monster_dist, dist)

                ang_to_m = math.atan2(dy, dx)
                ang_diff = (ang_to_m - light_angle_rad + math.pi) % (2 * math.pi) - math.pi
                in_light = light_active and (abs(ang_diff) < l_spread) and (dist < l_range) and has_line_of_sight(player_pos, m["pos"], walls)
                m["visible"] = in_light

                if debug_freeze_monsters:
                    m["frozen"] = True
                    m["alert"] = False
                else:
                    was_alert = m["alert"]
                    if in_light or (dist < detect_radius and has_line_of_sight(player_pos, m["pos"], walls)):
                        m["alert"] = True
                        if not was_alert:
                            play_sfx(SND_MONSTER_ROARS[m["type"] % len(SND_MONSTER_ROARS)])
                    elif dist > 380 and trapped_timer == 0:
                        m["alert"] = False

                    if m["alert"]:
                        any_monster_alert = True

                    if in_light and is_looking_straight and not is_blinking:
                        m["frozen"] = True
                        any_frozen = True
                        spd = 0.0
                        if tick % 18 == 0:
                            play_sfx(SND_FREEZE)
                    elif is_blinking:
                        m["frozen"] = False
                        m["alert"] = True
                        any_monster_alert = True
                        spd = m["speed"] * 2.25
                        screen_shake = 4
                    else:
                        m["frozen"] = False
                        spd = m["speed"] if m["alert"] else (m["speed"] * 0.65)

                    if not m["frozen"]:
                        if tick % 16 == 0:
                            slime_trails.append([m["pos"][0], m["pos"][1], 180])
                            if len(slime_trails) > 65:
                                slime_trails.pop(0)

                        if m["alert"] and dist > 0:
                            tx, ty = player_pos[0], player_pos[1]
                        else:
                            target_pt = m["patrol"] if m["to_patrol"] else m["home"]
                            tx, ty = target_pt[0], target_pt[1]
                            if math.hypot(tx - m["pos"][0], ty - m["pos"][1]) < 20:
                                m["to_patrol"] = not m["to_patrol"]

                        ddx = tx - m["pos"][0]
                        ddy = ty - m["pos"][1]
                        ddist = math.hypot(ddx, ddy)
                        if ddist > 0:
                            mdx = (ddx / ddist) * spd
                            mdy = (ddy / ddist) * spd
                            hx, hy = move_with_collision(m["pos"], mdx, mdy, 14, walls)
                            if hx:
                                slide_y = (spd if ddy >= 0 else -spd) if abs(ddy) > 1.0 else spd
                                move_with_collision(m["pos"], 0, slide_y, 14, walls)
                                if not m["alert"]:
                                    m["to_patrol"] = not m["to_patrol"]
                            if hy:
                                slide_x = (spd if ddx >= 0 else -spd) if abs(ddx) > 1.0 else spd
                                move_with_collision(m["pos"], slide_x, 0, 14, walls)
                                if not m["alert"]:
                                    m["to_patrol"] = not m["to_patrol"]

                if dist < 24 and game_state == "PLAYING":
                    game_state = "LOSE"
                    jumpscare_timer = JUMPSCARE_TOTAL_FRAMES
                    jumpscare_monster_type = m["type"]
                    level_deaths[current_level_idx] += 1
                    save_data["level_deaths"] = level_deaths
                    persist_save_data()
                    current_roast = random.choice(LOSE_ROASTS)
                    play_sfx(SND_JUMPSCARE)

            in_monster_danger_zone = (min_monster_dist < 250 or any_monster_alert) and not debug_freeze_monsters
            update_audio_channels("PLAYING", in_monster_zone=in_monster_danger_zone, lamp_lit=light_active)

            if in_monster_danger_zone:
                heartbeat_timer -= 1
                if heartbeat_timer <= 0:
                    play_sfx(SND_HEARTBEAT)
                    heartbeat_timer = max(16, int(min_monster_dist / 4.5))

            if lvl["overheat_enabled"]:
                if any_frozen and not light_overheated:
                    light_heat += 0.55
                    if light_heat >= 100.0:
                        light_heat = 100.0
                        light_overheated = True
                else:
                    light_heat = max(0.0, light_heat - 0.75)
                    if light_overheated and light_heat <= 20.0:
                        light_overheated = False

            if len(active_keys) == 0 and game_state == "PLAYING":
                if has_statue:
                    trigger_ending_sequence()
                elif exit_rect.collidepoint(player_pos[0], player_pos[1]):
                    if current_level_idx + 1 < len(LEVELS):
                        current_level_idx += 1
                        light_heat = 0.0
                        light_overheated = False
                        player_pos, player_vel, monsters, active_keys, active_clues = load_level(current_level_idx)
                        game_state = "LEVEL_INTRO"
                        intro_timer = 115
                    else:
                        trigger_ending_sequence()

        if game_state == "LOSE" and jumpscare_timer > 0:
            jumpscare_timer -= 1
            prog = 1.0 - (jumpscare_timer / JUMPSCARE_TOTAL_FRAMES)
            draw_cinematic_jumpscare(screen, prog, jumpscare_monster_type, tick)
        else:
            lit_world = pygame.Surface((WIDTH, HEIGHT))
            if current_floor_surf is not None:
                lit_world.blit(current_floor_surf, (0, 0))
            else:
                lit_world.fill((10, 9, 12))

            for fp in footprints:
                fp[2] -= 1
                if fp[2] > 0:
                    pygame.draw.circle(lit_world, (38, 36, 42), (int(fp[0]), int(fp[1])), 3)
            for st_pt in slime_trails:
                st_pt[2] -= 0.5
                if st_pt[2] > 0:
                    pygame.draw.circle(lit_world, (65, 16, 20), (int(st_pt[0]), int(st_pt[1])), 4)

            for tr in active_traps:
                if tr["revealed"] or tr["triggered"] or game_state != "PLAYING" or demo_god_vision or debug_disable_traps:
                    draw_hidden_trap(lit_world, tr, tick, disabled=debug_disable_traps)

            if has_statue and statue_pos:
                for k_pos in active_keys:
                    pygame.draw.line(lit_world, (125, 30, 45), (int(statue_pos[0]), int(statue_pos[1] - 4)), (int(k_pos[0]), int(k_pos[1])), 1)
                draw_cursed_statue(lit_world, statue_pos, len(active_keys), tick)

            if not has_statue:
                pr = int(20 + math.sin(tick * 0.08) * 4)
                exit_unlocked = (len(active_keys) == 0)
                exit_col = (0, 220, 145) if exit_unlocked else (220, 70, 70)
                pygame.draw.circle(lit_world, exit_col, exit_rect.center, pr, 2)
                pygame.draw.circle(lit_world, (150, 255, 220) if exit_unlocked else (140, 40, 40), exit_rect.center, 8)

            for k_pos in active_keys:
                draw_seal_item(lit_world, k_pos, tick)

            for dp in DUST_PARTICLES:
                dp[0] += dp[2]
                dp[1] += dp[3]
                if dp[0] < 25 or dp[0] > WIDTH - 25:
                    dp[2] *= -1
                if dp[1] < 25 or dp[1] > HEIGHT - 25:
                    dp[3] *= -1
                firefly_c = (210, 235, 130) if (tick + int(dp[0])) % 30 < 15 else (135, 125, 115)
                pygame.draw.circle(lit_world, firefly_c, (int(dp[0]), int(dp[1])), 1)

            if current_wall_surf is not None:
                lit_world.blit(current_wall_surf, (0, 0))

            for m in monsters:
                if m["visible"] or game_state != "PLAYING" or demo_god_vision or debug_freeze_monsters:
                    draw_realistic_monster(lit_world, m, player_pos, tick, global_paused=debug_freeze_monsters)

            draw_realistic_player(lit_world, player_pos, player_vel, light_angle_rad, tick, is_sprinting, holding_breath, exhausted, trapped_timer, light_active)

            canvas = pygame.Surface((WIDTH, HEIGHT))
            canvas.fill((5, 4, 6))

            for w in walls:
                pygame.draw.rect(canvas, (12, 11, 14), w)
                pygame.draw.rect(canvas, (24, 22, 28), w, 1)

            flicker = (min_monster_dist < 130 and not debug_freeze_monsters and random.random() < 0.14)
            pts = []
            if light_active and not flicker:
                pts = [tuple(player_pos)]
                for i in range(121):
                    ra = light_angle_rad - l_spread + (2 * l_spread * i / 120)
                    pts.append(cast_ray_fast(player_pos, ra, l_range, walls))

            if demo_god_vision:
                canvas.blit(lit_world, (0, 0))
                pygame.draw.circle(canvas, (80, 210, 255), (int(player_pos[0]), int(player_pos[1])), detect_radius, 1)
                if len(pts) > 2:
                    for p_ray in pts[1::6]:
                        pygame.draw.line(canvas, (255, 215, 90), player_pos, p_ray, 1)
                    pygame.draw.polygon(canvas, (255, 230, 120), pts, 2)
            else:
                mask_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                mask_surf.fill((0, 0, 0, 0))
                pygame.draw.circle(mask_surf, (255, 240, 210, 105), (int(player_pos[0]), int(player_pos[1])), 44)
                if len(pts) > 2:
                    pygame.draw.polygon(mask_surf, (255, 255, 255, 245), pts)

                lit_masked = lit_world.copy()
                lit_masked.blit(mask_surf, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
                canvas.blit(lit_masked, (0, 0))

                if len(pts) > 2:
                    glow_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                    pygame.draw.polygon(glow_surf, (255, 215, 140, 38), pts)
                    canvas.blit(glow_surf, (0, 0))

            if holding_breath or exhausted or trapped_timer > 0:
                alpha_v = 150 if trapped_timer > 0 else (int((100 - breath_oxygen) * 1.4) if holding_breath else 95)
                vig_col = (120, 10, 20, min(210, alpha_v)) if trapped_timer > 0 else (0, 0, 0, min(210, alpha_v))
                vig = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                pygame.draw.rect(vig, vig_col, (0, 0, WIDTH, HEIGHT), 45)
                canvas.blit(vig, (0, 0))

            if is_blinking and game_state == "PLAYING" and not demo_god_vision and not debug_freeze_monsters:
                canvas.fill((0, 0, 0))

            ox = random.randint(-2, 2) if ((min_monster_dist < 110 and not debug_freeze_monsters) or screen_shake > 0) and game_state == "PLAYING" else 0
            oy = random.randint(-2, 2) if ((min_monster_dist < 110 and not debug_freeze_monsters) or screen_shake > 0) and game_state == "PLAYING" else 0
            if screen_shake > 0:
                screen_shake -= 1

            screen.fill((0, 0, 0))
            screen.blit(canvas, (ox, oy))

            if debug_freeze_monsters or debug_disable_traps:
                flags_txt = []
                if debug_freeze_monsters:
                    flags_txt.append("DỪNG QUÁI [F2]")
                if debug_disable_traps:
                    flags_txt.append("TẮT BẪY [F3]")
                st = "DEBUG: " + " + ".join(flags_txt)
                col = (110, 255, 180)
            elif demo_god_vision:
                st = "CHẾ ĐỘ THẦN NHÃN DEMO [F1] - HIỂN THỊ RAYCASTING & AI"
                col = (110, 255, 180)
            elif trapped_timer > 0:
                st = "BỊ BẪY BÙA TRÓI CHÂN - ĐANG GỠ!"
                col = (255, 65, 85)
            elif light_overheated:
                st = "ĐÈN DƯƠNG HỎA QUÁ NHIỆT - ĐANG NGUỘI!"
                col = (255, 140, 40)
            elif is_blinking:
                st = "NHẮM MẮT - TÀ KHÍ XÂM NHẬP!"
                col = (255, 60, 80)
            elif any_frozen:
                st = "ĐÃ TRẤN ÁP HÓA ĐÁ LỆ QUỶ"
                col = (110, 245, 255)
            elif holding_breath:
                st = "ĐANG NÍN THỞ (GIẤU HƠI NGƯỜI)"
                col = (140, 220, 255)
            elif min_monster_dist >= 250 and not any_monster_alert:
                st = "YÊN TĨNH (ĐOM ĐÓM & LỬA ĐÈN HỎA)"
                col = (165, 225, 160)
            else:
                st = "LỆ QUỶ ĐANG RÌNH RẬP"
                col = (255, 85, 100)

            if has_statue:
                key_txt = f"Bùa trói tượng: {len(active_keys)}"
            else:
                key_txt = f"Ấn khóa: {len(active_keys)}" if len(lvl["keys"]) > 0 else "Cửa mộ mở"
            hud_text = f"Địa Cung B{current_level_idx + 1}/4  |  Lần thử: {attempts}  |  {key_txt}  |  {st}"
            screen.blit(font_sm.render(hud_text, True, col), (28, 22))

            if clue_banner_timer > 0 and active_clue_banner:
                clue_banner_timer -= 1
                banner_surf = pygame.Surface((WIDTH - 140, 38), pygame.SRCALPHA)
                banner_surf.fill((25, 18, 12, 215))
                pygame.draw.rect(banner_surf, (235, 180, 75), (0, 0, WIDTH - 140, 38), 1)
                screen.blit(banner_surf, (70, 56))
                clue_txt = font_sm.render(active_clue_banner, True, (255, 225, 140))
                screen.blit(clue_txt, (WIDTH // 2 - clue_txt.get_width() // 2, 65))

            pygame.draw.rect(screen, (35, 40, 52), (WIDTH - 195, 24, 165, 12), border_radius=4)
            stam_w = int((stamina / 100.0) * 165)
            stam_col = (220, 80, 80) if exhausted else (75, 225, 165)
            pygame.draw.rect(screen, stam_col, (WIDTH - 195, 24, stam_w, 12), border_radius=4)
            screen.blit(font_sm.render("Dương khí", True, (190, 200, 215)), (WIDTH - 275, 19))

            if lvl["overheat_enabled"]:
                pygame.draw.rect(screen, (35, 40, 52), (WIDTH - 195, 44, 165, 12), border_radius=4)
                bar_w = int((light_heat / 100.0) * 165)
                bar_col = (255, 70, 50) if light_overheated else (255, 190, 60)
                pygame.draw.rect(screen, bar_col, (WIDTH - 195, 44, bar_w, 12), border_radius=4)
                screen.blit(font_sm.render("Nhiệt đèn", True, (190, 200, 215)), (WIDTH - 275, 39))

            draw_cam_hud(screen)

            screen.blit(font_xs.render("[H]: Cam | [F1]: Xuyên tường | [F2]: Dừng quái | [F3]: Tắt bẫy | [F4]: Test Jumpscare | [F5]: Test Ending", True, (175, 170, 165)), (28, HEIGHT - 38))

            if game_state == "LOSE":
                overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                overlay.fill((25, 2, 6, 210))
                screen.blit(overlay, (0, 0))

                y_next = draw_wrapped_text(screen, f"BẠN ĐÃ BỊ ÁC QUỶ NUỐT CHỬNG! (Tử nạn lần thứ {attempts})", font_lg, (255, 65, 85), WIDTH // 2, HEIGHT // 2 - 95, WIDTH - 140, center=True)
                y_next = draw_wrapped_text(screen, f'"{current_roast}"', font_md, (255, 220, 110), WIDTH // 2, y_next + 14, WIDTH - 180, center=True)
                draw_wrapped_text(screen, "[Nhấn R để thử lại tầng mộ này  |  Nhấn M để về Sảnh Game]", font_sm, (200, 215, 230), WIDTH // 2, y_next + 22, WIDTH - 180, center=True)

            elif game_state == "WIN_ALL":
                victory_timer += 1
                overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                overlay.fill((6, 10, 16, 225))
                screen.blit(overlay, (0, 0))

                aura_r = int(105 + math.sin(victory_timer * 0.08) * 16)
                aura_s = pygame.Surface((300, 300), pygame.SRCALPHA)
                pygame.draw.circle(aura_s, (255, 215, 95, 38), (150, 150), aura_r)
                pygame.draw.circle(aura_s, (120, 245, 255, 45), (150, 150), int(aura_r * 0.65))
                screen.blit(aura_s, (WIDTH // 2 - 150, 25))

                if PLAYER_FRAMES:
                    p_win = pygame.transform.smoothscale(PLAYER_FRAMES[(tick // 8) % len(PLAYER_FRAMES)], (54, 60))
                    bro_win = pygame.transform.flip(p_win, True, False)
                    screen.blit(p_win, (WIDTH // 2 - 58, 145))
                    screen.blit(bro_win, (WIDTH // 2 + 8, 145))

                title_col = (245, 195, 85) if attempts > 2 else (80, 255, 185)
                roast_col = (255, 130, 130) if attempts > 2 else (130, 255, 210)
                y_next = draw_wrapped_text(screen, f"PHÁ VỠ BỨC TƯỢNG NGUYỀN RỦA! (Tổng: {attempts} lần)", font_lg, title_col, WIDTH // 2, 225, WIDTH - 140, center=True)
                y_next = draw_wrapped_text(screen, "LỜI NGUYỀN ĐÃ ĐƯỢC GIẢI TRỪ: Anh trai Minh và 3 đồng nghiệp khảo cổ đã trở lại thành người, cùng nhau bước qua cánh cổng ánh nắng sang thế giới mới!", font_sm, (220, 225, 235), WIDTH // 2, y_next + 8, WIDTH - 160, center=True)
                y_next = draw_wrapped_text(screen, f'"{current_roast}"', font_md, roast_col, WIDTH // 2, y_next + 10, WIDTH - 180, center=True)

                draw_button(screen, BTN_WIN_TEASER, "XEM TIẾP: HÉ LỘ CHƯƠNG II (THẾ GIỚI BÊN KIA) [N]", font_sm, mouse_pos, (110, 240, 255), (16, 32, 42))
                draw_button(screen, BTN_WIN_REPLAY, "Chơi lại từ đầu [R]", font_sm, mouse_pos, (245, 195, 85))
                draw_button(screen, BTN_WIN_LOBBY, "Về Sảnh Chính [M]", font_sm, mouse_pos, (110, 240, 255))

    pygame.display.flip()
    clock.tick(60)

if CUSTOM_BGM_LOADED:
    pygame.mixer.music.stop()
for ch in [bgm_channel, env_channel, breath_channel, footstep_channel]:
    if ch is not None:
        ch.stop()
cap.release()
detector.close()
pygame.quit()