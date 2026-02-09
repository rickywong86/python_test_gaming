# main.py — Turn-based Quiz Duel (Config) + Countdown Quiz + Play Again/Quit
# Desktop: pip install pygame  (or) pip install pygame-ce
# Web: pip install "pygame-ce>=2.5" pygbag  → pygbag .

import asyncio
import json
import os
import random
import pygame
from enum import Enum, auto
from dataclasses import dataclass
from typing import List, Tuple, Optional, Dict
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent
def get_asset_path(rel: str) -> str:
    return str((BASE_DIR / rel).as_posix())

# Optional Pillow for animated GIFs (desktop friendly; on web prefer static images)
try:
    from PIL import Image, ImageSequence
    PIL_AVAILABLE = True
except Exception:
    PIL_AVAILABLE = False

# ---------- UI constants ----------
W, H = 1024, 900
BG = (20, 22, 28)
PANEL = (33, 36, 44)
TEXT = (235, 238, 245)
TEXT_DIM = (170, 175, 185)
ACCENT = (90, 210, 140)
RED = (230, 80, 80)
BLUE = (90, 150, 255)
WARN = (255, 180, 80)
ERR = (235, 90, 90)
FPS = 60

# Quiz countdown seconds (change to taste)
QUIZ_SECONDS = 30

# ---------- Phases ----------
class Phase(Enum):
    LANDING_P1 = auto()
    LANDING_P2 = auto()
    CHOOSE_ACTION = auto()
    QUIZ_ACTIVE = auto()
    RESOLVING = auto()
    GAME_OVER = auto()

class PlayerSide(Enum):
    P1 = 0
    P2 = 1

# ---------- Data models ----------
@dataclass
class Attack:
    name: str
    damage: int
    atype: str = ""
    grade: str = "easy"   # links to a grade key in questions.json

@dataclass
class CharacterDef:
    key: str
    name: str
    base_hp: int
    color: Tuple[int, int, int]
    image_path: Optional[str]
    scale: float
    attacks: List[Attack]
    blurb: str

@dataclass
class Question:
    q: str
    choices: List[str]
    answer_index: int
    image: Optional[str] = None  # NEW

class Fighter:
    def __init__(self, char_def: CharacterDef, x: int, y: int, mirror: bool = False):
        self.char = char_def
        self.color = char_def.color
        self.x = x
        self.y = y
        self.hp = char_def.base_hp

        # Animation frames
        self.frames: List[pygame.Surface] = []
        self.durations: List[int] = []
        self.anim_idx = 0
        self.anim_accum = 0.0

        # NEW: whether to mirror (flip horizontally)
        self.mirror = mirror

    def alive(self) -> bool:
        return self.hp > 0

    def load_visuals(self):
        """Load static image or GIF frames; if mirror=True, flip frames horizontally."""
        path = self.char.image_path
        if not path or not os.path.exists(path):
            return
        ext = os.path.splitext(path.lower())[1]
        try:
            if ext == ".gif" and PIL_AVAILABLE:
                self._load_gif(path, self.char.scale)
            else:
                self._load_static(path, self.char.scale)
        except Exception as e:
            print(f"[warn] Could not load image {path}: {e}")

        # NEW: apply mirroring to all frames if needed
        if self.mirror and self.frames:
            self.frames = [pygame.transform.flip(f, True, False) for f in self.frames]

    def _load_static(self, path: str, scale: float):
        surf = pygame.image.load(path).convert_alpha()
        if scale != 1.0:
            w, h = surf.get_width(), surf.get_height()
            surf = pygame.transform.smoothscale(surf, (int(w * scale), int(h * scale)))
        self.frames = [surf]
        self.durations = [1000]

    def _load_gif(self, path: str, scale: float):
        frames: List[pygame.Surface] = []
        durs: List[int] = []
        with Image.open(path) as im:
            for frame in ImageSequence.Iterator(im):
                frame = frame.convert("RGBA")
                if scale != 1.0:
                    w = int(frame.width * scale)
                    h = int(frame.height * scale)
                    frame = frame.resize((w, h), Image.BICUBIC)
                raw = frame.tobytes()
                surf = pygame.image.fromstring(raw, frame.size, "RGBA").convert_alpha()
                frames.append(surf)
                durs.append(int(frame.info.get("duration", 100)))
        if not any(durs):
            durs = [100] * len(frames)
        self.frames, self.durations = frames, durs

    def update_animation(self, dt: float):
        if not self.frames or len(self.frames) == 1:
            return
        self.anim_accum += dt * 1000.0
        while self.anim_accum >= self.durations[self.anim_idx]:
            self.anim_accum -= self.durations[self.anim_idx]
            self.anim_idx = (self.anim_idx + 1) % len(self.frames)

    def draw(self, surface: pygame.Surface):
        if self.frames:
            current = self.frames[self.anim_idx]
            rect = current.get_rect(center=(self.x, self.y))
            surface.blit(current, rect.topleft)
        else:
            # Fallback if no image: simple facing indicator
            # (draw a triangle pointing left if mirror=True, else right)
            r = 52
            cx, cy = self.x, self.y
            if self.mirror:
                pts = [(cx - r, cy), (cx + r//2, cy - r//2), (cx + r//2, cy + r//2)]
            else:
                pts = [(cx + r, cy), (cx - r//2, cy - r//2), (cx - r//2, cy + r//2)]
            pygame.draw.polygon(surface, self.color, pts)

# ---------- UI helpers ----------
class Button:
    def __init__(self, rect, label, font, enabled=True):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.font = font
        self.enabled = enabled

    def draw(self, surface):
        mx, my = pygame.mouse.get_pos()
        hover = self.rect.collidepoint(mx, my)
        base = (48, 52, 62) if self.enabled else (42, 44, 50)
        hover_c = (62, 68, 80)
        col = hover_c if (hover and self.enabled) else base
        pygame.draw.rect(surface, col, self.rect, border_radius=8)
        txt = self.font.render(self.label, True, TEXT if self.enabled else TEXT_DIM)
        surface.blit(txt, (self.rect.x + 14, self.rect.y + (self.rect.h - txt.get_height()) // 2))

    def clicked(self, ev):
        return self.enabled and ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and self.rect.collidepoint(ev.pos)

def draw_hp_bar(surface, x, y, w, h, hp, hp_max, color):
    pygame.draw.rect(surface, (70, 74, 84), (x, y, w, h), border_radius=6)
    ratio = 0 if hp_max <= 0 else max(0, min(1, hp / hp_max))
    if ratio > 0:
        pygame.draw.rect(surface, color, (x + 2, y + 2, int((w - 4) * ratio), h - 4), border_radius=6)

# ---------- Quiz modal with countdown ----------
class QuizModal:
    """
    Presents a multiple-choice question with a countdown, an optional image,
    and a layout that prevents overlaps (image scales down if needed).
    """
    def __init__(self, font, small_font):
        self.font = font
        self.small = small_font
        self.active = False

        self.question = ""
        self.options: List[Tuple[str, bool]] = []
        self.option_buttons: List[Button] = []

        self.modal_rect = pygame.Rect(120, 80, W - 240, H - 160)
															   
															   

        # Countdown
        self.time_left = 0.0
        self.total_time = 0.0
        self._auto_result: Optional[bool] = None

        # Image
        self.image_surf: Optional[pygame.Surface] = None
        self.image_rect: Optional[pygame.Rect] = None
        self._img_max_w = 0
        self._img_max_h = 0
        self._img_min_h = 80  # do not shrink below this
        self._img_present = False

        # Layout cache
        self._content_left = 0
        self._question_top = 0
        self._question_lines: List[pygame.Surface] = []

    # ---- small helpers ----
    def _wrap_text(self, text: str, font: pygame.font.Font, max_w: int) -> List[pygame.Surface]:
        """
        Simple greedy word wrap; returns a list of rendered surfaces.
        """
        words = text.split()
        lines = []
        cur = ""
        for w in words:
            test = (cur + " " + w).strip()
            if font.size(test)[0] <= max_w:
                cur = test
            else:
                if cur:
                    lines.append(font.render(cur, True, TEXT))
                cur = w
        if cur:
            lines.append(font.render(cur, True, TEXT))
        return lines

    def _scale_image_to(self, surf: pygame.Surface, max_w: int, max_h: int) -> pygame.Surface:
        w, h = surf.get_width(), surf.get_height()
        scale = min(max_w / w, max_h / h, 1.0)
        if scale < 1.0:
            surf = pygame.transform.smoothscale(surf, (int(w * scale), int(h * scale)))
        return surf

    def open(self, question: str, options: List[Tuple[str, bool]], seconds: int,
             image_path: Optional[str] = None):
        self.active = True
        self.question = question
        self.options = options[:]
        self.option_buttons.clear()
        self.time_left = float(seconds)
        self.total_time = float(seconds)
        self._auto_result = None

        # Content box inside modal (leave margins for border & title/timer)
        margin = 24
        title_h = 28  # approx for countdown/titles row
        bar_h = 20    # progress bar + gap area
        top_reserved = margin + title_h + bar_h

        # Horizontal content area inside modal
        self._content_left = self.modal_rect.x + margin
        content_w = self.modal_rect.w - 2 * margin
        y_cursor = self.modal_rect.y + top_reserved

        # Prepare image bounds
        self._img_max_w = content_w
        self._img_max_h = 220  # initial cap
        self._img_present = False
        self.image_surf = None
        self.image_rect = None

        # Try to load & scale image (if provided)
        if image_path:
            try:
                # IMPORTANT: resolve relative to project root (use your helper if you have one)
                surf = pygame.image.load(get_asset_path(image_path)).convert_alpha()
                surf = self._scale_image_to(surf, self._img_max_w, self._img_max_h)													   
                self.image_surf = surf
                self.image_rect = surf.get_rect(topleft=(self._content_left, y_cursor))
                self._img_present = True
																						  
                y_cursor = self.image_rect.bottom + 12
            except Exception as e:
                print(f"[warn] failed to load question image {image_path}: {e}")
                # continue layout without image
							
        # Wrap question to content width
        self._question_lines = self._wrap_text(self.question, self.small, content_w)
        self._question_top = y_cursor
        y_cursor += sum(line.get_height() for line in self._question_lines) + 16

        # Place option buttons (compute first; draw later)
        btn_h = 46
        gap = 12
        btn_w = content_w
        ox = self._content_left
        oy = y_cursor
        self.option_buttons = []
        for i, (text, _ok) in enumerate(self.options):
            self.option_buttons.append(Button((ox, oy + i * (btn_h + gap), btn_w, btn_h), text, self.small, enabled=True))
        buttons_bottom = (oy + len(self.options) * (btn_h + gap)) - gap

        # If options go past the modal bottom, try shrinking the image (if present)
        space_bottom = self.modal_rect.bottom - margin
        if buttons_bottom > space_bottom and self._img_present and self.image_surf is not None:
            # Iteratively shrink image height until everything fits or we hit min height
            max_shrink_steps = 6
            step = 0
            while buttons_bottom > space_bottom and step < max_shrink_steps:
                step += 1
                # compute a new max image height (reduce by ~15% each pass)
                self._img_max_h = max(self._img_min_h, int(self._img_max_h * 0.85))
                # re-scale and reflow
                surf = self._scale_image_to(self.image_surf, self._img_max_w, self._img_max_h)
                self.image_surf = surf
                self.image_rect = surf.get_rect(topleft=(self._content_left, self.modal_rect.y + top_reserved))
                y_cursor = self.image_rect.bottom + 12

                # recompute text placement and buttons
                self._question_top = y_cursor
                y_cursor += sum(line.get_height() for line in self._question_lines) + 16
                oy = y_cursor
                for i, btn in enumerate(self.option_buttons):
                    btn.rect.topleft = (ox, oy + i * (btn_h + gap))
                buttons_bottom = (oy + len(self.options) * (btn_h + gap)) - gap

        # Final clamp: if we *still* overflow, nudge buttons up by collapsing spacing a little
        if buttons_bottom > space_bottom:
            overflow = buttons_bottom - space_bottom
            # Reduce gaps a bit (not below 6 px)
            new_gap = max(6, gap - overflow // max(1, len(self.options)))
            oy = self._question_top + sum(line.get_height() for line in self._question_lines) + 16
            for i, btn in enumerate(self.option_buttons):
                btn.rect.topleft = (ox, oy + i * (btn_h + new_gap))

    def update(self, dt: float):
        if not self.active:
            return
        if self.time_left > 0:
            self.time_left = max(0.0, self.time_left - dt)
        if self.time_left == 0 and self._auto_result is None:
            self._auto_result = False  # time's up → auto incorrect
									 

    def pending_timeout_result(self) -> Optional[bool]:
		   
																							
		   
        if self._auto_result is not None:
            res = self._auto_result
            self._auto_result = None
            self.active = False
            return res
        return None

    def draw(self, surface):
        # backdrop + panel
        dim = pygame.Surface((W, H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 140))
        surface.blit(dim, (0, 0))
        pygame.draw.rect(surface, (40, 44, 54), self.modal_rect, border_radius=10)
        pygame.draw.rect(surface, (90, 96, 110), self.modal_rect, width=2, border_radius=10)

        # title + timer
        title = self.font.render("Answer the question to hit!", True, ACCENT)
        surface.blit(title, (self.modal_rect.x + 24, self.modal_rect.y + 16))

							  
        tcol = ACCENT if self.time_left > 5 else (WARN if self.time_left > 2 else ERR)
        timer_text = self.font.render(f"Time: {int(self.time_left)}s", True, tcol)
        surface.blit(timer_text, (self.modal_rect.right - timer_text.get_width() - 24, self.modal_rect.y + 16))

        # progress bar
        bar_w = self.modal_rect.w - 48
        bar_h = 12
        bx = self.modal_rect.x + 24
        by = self.modal_rect.y + 60
        pygame.draw.rect(surface, (70, 74, 84), (bx, by, bar_w, bar_h), border_radius=6)
        if self.total_time > 0:
            ratio = max(0.0, min(1.0, self.time_left / self.total_time))
            fill_w = int(bar_w * ratio)
            pygame.draw.rect(surface, tcol, (bx + 2, by + 2, max(0, fill_w - 4), bar_h - 4), border_radius=6)

		
        # image (optional)
        if self._img_present and self.image_surf and self.image_rect:
            surface.blit(self.image_surf, self.image_rect.topleft)

        # wrapped question lines
        y = self._question_top
        for line in self._question_lines:
            surface.blit(line, (self._content_left, y))
            y += line.get_height()

        # buttons
        for btn in self.option_buttons:
            btn.draw(surface)

    def handle_event(self, ev):
        if not self.active:
            return None
        for btn, (_text, is_ok) in zip(self.option_buttons, self.options):
            if btn.clicked(ev):
                self.active = False
                return bool(is_ok)
        return None

# ---------- Config loading ----------
def load_characters(path: str):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    allow_mirror = bool(data.get("allow_mirror_picks", True))
    default_hp = int(data.get("default_player_hp", 24))
    roster: List[CharacterDef] = []

    for c in data.get("characters", []):
        key = c.get("key") or c.get("name")
        name = c.get("name", key)
        base_hp = int(c.get("hp", default_hp))
        color = tuple(c.get("color", [200, 200, 200]))
        image_path = c.get("image")
        scale = float(c.get("scale", 1.0))
        blurb = c.get("blurb", "")

        attacks = []
        for a in c.get("attacks", []):
            attacks.append(Attack(
                name=a.get("name", "Attack"),
                damage=int(a.get("damage", 5)),
                atype=str(a.get("type", "")),
                grade=str(a.get("grade", "easy"))
            ))

        roster.append(CharacterDef(
            key=key, name=name, base_hp=base_hp, color=color,
            image_path=image_path, scale=scale, attacks=attacks, blurb=blurb
        ))
    return allow_mirror, default_hp, roster

def load_questions(path: str) -> Dict[str, List[Question]]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    grades = data.get("grades", {}) if "grades" in data else data
    bank: Dict[str, List[Question]] = {}
    for grade_key, qlist in grades.items():
        bank[grade_key] = []
        for item in qlist:
            q = str(item.get("q", ""))
            choices = list(item.get("choices", []))
            if not choices:
                continue
            ans = int(item.get("answer", 0))
            ans = max(0, min(ans, len(choices) - 1))
            img = item.get("image")  # NEW
            bank[grade_key].append(
                Question(q=q, choices=choices, answer_index=ans, image=img)  # NEW
            )
    return bank

def pick_question_for_grade(grade: str, bank: Dict[str, List[Question]]) -> Tuple[str, List[Tuple[str, bool]], Optional[str]]:
    qlist = bank.get(grade, [])
    if not qlist:
        non_empty = [(g, lst) for g, lst in bank.items() if lst]
        if not non_empty:
            return ("No questions available.", [("OK", True)], None)
        grade, qlist = random.choice(non_empty)

    item = random.choice(qlist)
    opts = [(text, i == item.answer_index) for i, text in enumerate(item.choices)]
    random.shuffle(opts)
    return item.q, opts, item.image  # NEW: return image path

# ---------- Character selection UI ----------
class CharacterCard:
    def __init__(self, rect: pygame.Rect, char_def: CharacterDef, font, small, tiny, preview: Optional[pygame.Surface]):
        self.rect = rect
        self.char_def = char_def
        self.font = font
        self.small = small
        self.tiny = tiny
        self.preview = preview
        self.btn = Button((rect.x + 16, rect.y + rect.h - 56, rect.w - 32, 40), "Select", font, enabled=True)

    def draw(self, surface, disabled=False):
        r = self.rect
        pygame.draw.rect(surface, (44, 48, 56), r, border_radius=10)
        pygame.draw.rect(surface, (88, 92, 104), r, width=2, border_radius=10)

        cx, cy = r.x + r.w // 2, r.y + 70
        if self.preview is not None:
            pre_rect = self.preview.get_rect(center=(cx, cy))
            surface.blit(self.preview, pre_rect.topleft)
        else:
            pygame.draw.circle(surface, self.char_def.color, (cx, cy), 36)

        name = self.font.render(self.char_def.name, True, TEXT)
        surface.blit(name, (r.x + (r.w - name.get_width()) // 2, r.y + 120))

        blurb = self.tiny.render(self.char_def.blurb, True, TEXT_DIM)
        surface.blit(blurb, (r.x + 16, r.y + 150))

        y = r.y + 176
        for atk in self.char_def.attacks:
            label = f"• {atk.name} (−{atk.damage})"
            if atk.atype:
                label += f" [{atk.atype}]"
            label += f"  <{atk.grade}>"
            line = self.tiny.render(label, True, TEXT)
            surface.blit(line, (r.x + 16, y))
            y += 20

        self.btn.enabled = not disabled
        self.btn.draw(surface)

    def clicked(self, ev):
        return self.btn.clicked(ev)

# ---------- Main game ----------
async def main():
    pygame.init()
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("Turn-based Quiz Duel (Config + Countdown)")

    clock = pygame.time.Clock()
    font = pygame.font.Font(None, 34)
    small = pygame.font.Font(None, 28)
    tiny = pygame.font.Font(None, 22)

    base = os.path.dirname(__file__)
    characters_path = os.path.join(base, "characters.json")
    questions_path = os.path.join(base, "questions.json")

    if not os.path.exists(characters_path) or not os.path.exists(questions_path):
        print("[error] Missing characters.json and/or questions.json next to main.py")
        return

    allow_mirror, _default_hp, roster = load_characters(characters_path)
    question_bank = load_questions(questions_path)

    # Build character cards with previews
    pad, cols = 20, 3
    card_w = (W - (cols + 1) * pad) // cols
    card_h = 300
    card_y = 140
    cards: List[CharacterCard] = []

    previews: List[Optional[pygame.Surface]] = []
    for cdef in roster:
        preview_surf = None
        if cdef.image_path and os.path.exists(cdef.image_path):
            try:
                ext = os.path.splitext(cdef.image_path.lower())[1]
                if ext == ".gif" and PIL_AVAILABLE:
                    with Image.open(cdef.image_path) as im:
                        frame = next(ImageSequence.Iterator(im))
                        frame = frame.convert("RGBA")
                        scale = cdef.scale * 0.8
                        w = int(frame.width * scale)
                        h = int(frame.height * scale)
                        frame = frame.resize((w, h), Image.BICUBIC)
                        raw = frame.tobytes()
                        preview_surf = pygame.image.fromstring(raw, frame.size, "RGBA").convert_alpha()
                else:
                    surf = pygame.image.load(cdef.image_path).convert_alpha()
                    if cdef.scale != 1.0:
                        w, h = surf.get_width(), surf.get_height()
                        surf = pygame.transform.smoothscale(surf, (int(w * cdef.scale * 0.8), int(h * cdef.scale * 0.8)))
                    preview_surf = surf
            except Exception as e:
                print(f"[warn] preview failed for {cdef.name}: {e}")
        previews.append(preview_surf)

    for i, cdef in enumerate(roster):
        row, col = divmod(i, cols)
        x = pad + col * (card_w + pad)
        y = card_y + row * (card_h + pad)
        cards.append(CharacterCard(pygame.Rect(x, y, card_w, card_h), cdef, small, tiny, tiny, previews[i]))

    # State
    phase = Phase.LANDING_P1
    chosen_p1: Optional[CharacterDef] = None
    chosen_p2: Optional[CharacterDef] = None

    p1: Optional[Fighter] = None
    p2: Optional[Fighter] = None

    # Attack buttons
    btn_a = Button((40, H - 120, 300, 46), "Attack A", font)
    btn_b = Button((360, H - 120, 300, 46), "Attack B", font)

    # Post-game buttons
    btn_play_again = Button((W // 2 - 200, H // 2 + 10, 200, 46), "Play Again", font)
    btn_quit       = Button((W // 2 +  20, H // 2 + 10, 160, 46), "Quit", font)

    current = PlayerSide.P1
    quiz = QuizModal(font, small)
    last_result_text = ""
    result_timer = 0.0
    pending_damage = 0

    def reset_to_landing():
        nonlocal phase, chosen_p1, chosen_p2, p1, p2, current, last_result_text, result_timer
        phase = Phase.LANDING_P1
        chosen_p1 = None
        chosen_p2 = None
        p1 = None
        p2 = None
        current = PlayerSide.P1
        last_result_text = ""
        result_timer = 0.0

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0

        # Update quiz countdown (if active)
        if phase == Phase.QUIZ_ACTIVE:
            quiz.update(dt)
            # If the timer has just elapsed, resolve as incorrect
            auto = quiz.pending_timeout_result()
            if auto is not None and p1 and p2:
                tgt = p2 if current == PlayerSide.P1 else p1
                dmg = 0  # time-out counts as wrong
                tgt.hp = max(0, tgt.hp - dmg)
                last_result_text = "Time's up! Attack missed."
                phase = Phase.RESOLVING
                result_timer = 1.2

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                if phase == Phase.GAME_OVER:
                    running = False
                else:
                    running = False

            # Character select
            if phase in (Phase.LANDING_P1, Phase.LANDING_P2):
                if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                    for idx, card in enumerate(cards):
                        disabled = (phase == Phase.LANDING_P2 and not allow_mirror and chosen_p1 == roster[idx])
                        if not disabled and card.clicked(ev):
                            if phase == Phase.LANDING_P1:
                                chosen_p1 = roster[idx]
                                phase = Phase.LANDING_P2
                            else:
                                chosen_p2 = roster[idx]     
                                p1 = Fighter(chosen_p1, x=220, y=H // 2 - 20, mirror=False)
                                p2 = Fighter(chosen_p2, x=W - 220, y=H // 2 - 20, mirror=True)
                                p1.load_visuals(); p2.load_visuals()
                                current = PlayerSide.P1
                                phase = Phase.CHOOSE_ACTION
                            break

            # Quiz resolution (user clicks)
            elif phase == Phase.QUIZ_ACTIVE:
                res = quiz.handle_event(ev)
                if res is not None and p1 and p2:
                    tgt = p2 if current == PlayerSide.P1 else p1
                    dmg = pending_damage if res else 0
                    tgt.hp = max(0, tgt.hp - dmg)
                    last_result_text = ("Correct! -" + str(dmg) + " HP") if res else "Wrong! Attack missed."
                    phase = Phase.RESOLVING
                    result_timer = 1.2

            # Attack selection
            elif phase == Phase.CHOOSE_ACTION and p1 and p2:
                if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                    attacker = p1 if current == PlayerSide.P1 else p2
                    attacks = attacker.char.attacks
                    if len(attacks) < 1:
                        attacks = [Attack("Fallback", 5, "basic", "easy")]
                    if len(attacks) < 2:
                        attacks = attacks + [Attack("Fallback+", 7, "basic", attacks[0].grade)]
                    a1, a2 = attacks[0], attacks[1]

                    if btn_a.clicked(ev):
                        pending_damage = a1.damage
                        q, opts, img_path = pick_question_for_grade(a1.grade, question_bank)
                        quiz.open(q, opts, seconds=QUIZ_SECONDS, image_path=img_path)
                        phase = Phase.QUIZ_ACTIVE
                    elif btn_b.clicked(ev):
                        pending_damage = a2.damage
                        q, opts, img_path = pick_question_for_grade(a2.grade, question_bank)
                        quiz.open(q, opts, seconds=QUIZ_SECONDS, image_path=img_path)
                        phase = Phase.QUIZ_ACTIVE

            # Post-game input (Play Again / Quit)
            elif phase == Phase.GAME_OVER:
                if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                    if btn_play_again.clicked(ev):
                        reset_to_landing()
                    elif btn_quit.clicked(ev):
                        running = False
                elif ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_r:
                        reset_to_landing()
                    elif ev.key in (pygame.K_q, pygame.K_ESCAPE):
                        running = False

        # Turn switching & victory
        if phase == Phase.RESOLVING and p1 and p2:
            result_timer -= dt
            if not p1.alive() or not p2.alive():
                phase = Phase.GAME_OVER
            elif result_timer <= 0:
                current = PlayerSide.P2 if current == PlayerSide.P1 else PlayerSide.P1
                phase = Phase.CHOOSE_ACTION
                last_result_text = ""

        # Animations
        if p1: p1.update_animation(dt)
        if p2: p2.update_animation(dt)

        # Draw
        screen.fill(BG)
        pygame.draw.rect(screen, PANEL, (0, 0, W, 80))
        title = pygame.font.Font(None, 40).render("Turn-based Quiz Duel (Config + Countdown)", True, ACCENT)
        screen.blit(title, (20, 20))

        if phase in (Phase.LANDING_P1, Phase.LANDING_P2):
            prompt = "Player Red: choose your character" if phase == Phase.LANDING_P1 else "Player Blue: choose your character"
            pcol = RED if phase == Phase.LANDING_P1 else BLUE
            screen.blit(pygame.font.Font(None, 36).render(prompt, True, pcol), (20, 90))

            for i, card in enumerate(cards):
                disabled = (phase == Phase.LANDING_P2 and not allow_mirror and chosen_p1 == roster[i])
                card.draw(screen, disabled=disabled)

            if chosen_p1 and phase == Phase.LANDING_P2:
                badge = small.render(f"P1 chose: {chosen_p1.name}", True, RED)
                screen.blit(badge, (20, 120))

        else:
            pygame.draw.rect(screen, PANEL, (0, H - 160, W, 160))
            ctext = f"Current: {chosen_p1.name if current == PlayerSide.P1 else chosen_p2.name}"
            ccol = RED if current == PlayerSide.P1 else BLUE
            screen.blit(pygame.font.Font(None, 34).render(ctext, True, ccol), (20, 90))

            if p1 and p2:
                p1.draw(screen); p2.draw(screen)
                screen.blit(small.render(p1.char.name, True, TEXT), (p1.x - 40, p1.y - 84))
                screen.blit(small.render(p2.char.name, True, TEXT), (p2.x - 40, p2.y - 84))
                draw_hp_bar(screen, p1.x - 90, p1.y + 60, 180, 14, p1.hp, p1.char.base_hp, p1.color)
                draw_hp_bar(screen, p2.x - 90, p2.y + 60, 180, 14, p2.hp, p2.char.base_hp, p2.color)

                attacks = (p1.char.attacks if current == PlayerSide.P1 else p2.char.attacks)
                if len(attacks) < 1:
                    attacks = [Attack("Fallback", 5, "basic", "easy")]
                if len(attacks) < 2:
                    attacks = attacks + [Attack("Fallback+", 7, "basic", attacks[0].grade)]
                a1, a2 = attacks[0], attacks[1]

                btn_a.label = f"{a1.name} (−{a1.damage}) [{a1.grade}]"
                btn_b.label = f"{a2.name} (−{a2.damage}) [{a2.grade}]"

                enable = (phase == Phase.CHOOSE_ACTION)
                btn_a.enabled = enable
                btn_b.enabled = enable
                btn_a.draw(screen); btn_b.draw(screen)

                hint = pygame.font.Font(None, 24).render(
                    f"Pick an attack → answer in {QUIZ_SECONDS}s or it counts as wrong.",
                    True, TEXT_DIM
                )
                screen.blit(hint, (40, H - 160 + 12))

            if phase == Phase.RESOLVING:
                toast = pygame.font.Font(None, 36).render(
                    last_result_text, True, ACCENT if "Correct" in last_result_text else RED
                )
                screen.blit(toast, ((W - toast.get_width()) // 2, 20))

            if phase == Phase.QUIZ_ACTIVE:
                quiz.draw(screen)

            if phase == Phase.GAME_OVER and p1 and p2:
                winner = chosen_p2.name if p2.alive() else chosen_p1.name
                dim = pygame.Surface((W, H), pygame.SRCALPHA)
                dim.fill((0, 0, 0, 160))
                screen.blit(dim, (0, 0))

                panel_rect = pygame.Rect(W // 2 - 260, H // 2 - 110, 520, 220)
                pygame.draw.rect(screen, (40, 44, 54), panel_rect, border_radius=12)
                pygame.draw.rect(screen, (90, 96, 110), panel_rect, width=2, border_radius=12)

                title2 = pygame.font.Font(None, 40).render(f"{winner} wins!", True, ACCENT)
                msg   = pygame.font.Font(None, 30).render("Play again or Quit?", True, TEXT)
                screen.blit(title2, (panel_rect.centerx - title2.get_width() // 2, panel_rect.y + 24))
                screen.blit(msg,    (panel_rect.centerx - msg.get_width()    // 2, panel_rect.y + 70))

                btn_play_again.draw(screen)
                btn_quit.draw(screen)

                hint2 = pygame.font.Font(None, 24).render("Hotkeys: R = Play Again, Q / Esc = Quit", True, TEXT_DIM)
                screen.blit(hint2, (panel_rect.centerx - hint2.get_width() // 2, panel_rect.bottom - 36))

        pygame.display.flip()
        # Important for pygbag/web:
        await asyncio.sleep(0)

# Entry point
asyncio.run(main())
