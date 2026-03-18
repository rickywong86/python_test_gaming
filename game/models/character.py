from dataclasses import dataclass
from typing import List, Tuple, Optional
import pygame, os
from PIL import Image, ImageSequence  # optional; wrap try/except if you want
from game.core.assets import get_asset_path

@dataclass
class Attack:
    name: str
    damage: int
    atype: str = ""
    grade: str = "easy"

@dataclass
class CharacterDef:
    key: str
    name: str
    base_hp: int
    color: Tuple[int,int,int]
    image_path: Optional[str]
    scale: float
    attacks: List[Attack]
    blurb: str

class Fighter:
    def __init__(self, char_def: CharacterDef, x: int, y: int, mirror: bool=False):
        self.char   = char_def
        self.x, self.y = x, y
        self.hp     = char_def.base_hp
        self.color  = char_def.color
        self.frames: List[pygame.Surface] = []
        self.durations: List[int] = []
        self.anim_idx = 0
        self.anim_accum = 0.0
        self.mirror = mirror

    def alive(self) -> bool: return self.hp > 0

    def load_visuals(self):
        p = self.char.image_path
        if not p: return
        abs_path = get_asset_path(p)
        ext = os.path.splitext(abs_path.lower())[1]
        try:
            if ext == ".gif":
                self._load_gif(abs_path, self.char.scale)
            else:
                self._load_static(abs_path, self.char.scale)
        except Exception as e:
            print("[warn] visual load failed:", e)
        if self.mirror and self.frames:
            self.frames = [pygame.transform.flip(f, True, False) for f in self.frames]

    def _load_static(self, path: str, scale: float):
        surf = pygame.image.load(path).convert_alpha()
        if scale != 1.0:
            w,h = surf.get_width(), surf.get_height()
            surf = pygame.transform.smoothscale(surf, (int(w*scale), int(h*scale)))
        self.frames, self.durations = [surf], [1000]

    def _load_gif(self, path: str, scale: float):
        frames, durs = [], []
        with Image.open(path) as im:
            for fr in ImageSequence.Iterator(im):
                fr = fr.convert("RGBA")
                if scale != 1.0:
                    w,h = int(fr.width*scale), int(fr.height*scale)
                    fr = fr.resize((w,h), Image.BICUBIC)
                raw = fr.tobytes()
                surf = pygame.image.fromstring(raw, fr.size, "RGBA").convert_alpha()
                frames.append(surf)
                durs.append(int(fr.info.get("duration", 100)))
        if not any(durs): durs = [100]*len(frames)
        self.frames, self.durations = frames, durs

    def update_animation(self, dt: float):
        if len(self.frames) <= 1: return
        self.anim_accum += dt*1000.0
        while self.anim_accum >= self.durations[self.anim_idx]:
            self.anim_accum -= self.durations[self.anim_idx]
            self.anim_idx = (self.anim_idx + 1) % len(self.frames)

    def draw(self, screen: pygame.Surface):
        if self.frames:
            img = self.frames[self.anim_idx]
            rect = img.get_rect(center=(self.x, self.y))
            screen.blit(img, rect.topleft)
        else:
            pygame.draw.circle(screen, self.color, (self.x, self.y), 52)