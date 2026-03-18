# game/scenes/landing.py
import pygame
from typing import List, Optional, Tuple
from game.core.scene import Scene
from game.core.constants import W, H, PANEL, TEXT, TEXT_DIM, RED, BLUE
from game.services.config_loader import load_characters, load_questions
from game.core.assets import get_asset_path
from game.scenes.battle import BattleScene

class LandingScene(Scene):
    def enter(self):
        self.font  = pygame.font.Font(None, 34)
        self.small = pygame.font.Font(None, 26)
        self.tiny  = pygame.font.Font(None, 22)

        # Load configs
        self.allow_mirror, self.default_hp, self.roster = load_characters("characters.json")
        self.bank = load_questions("questions.json")
        print("Loaded characters:", len(self.roster))

        # Layout for 3-per-row card grid
        self.pad = 20
        self.cols = 3
        self.card_w = (W - (self.cols + 1) * self.pad) // self.cols
        self.card_h = 300
        self.card_y = 140

        # Build card rects
        self.cards: List[pygame.Rect] = []
        for i, _c in enumerate(self.roster):
            row, col = divmod(i, self.cols)
            x = self.pad + col * (self.card_w + self.pad)
            y = self.card_y + row * (self.card_h + self.pad)
            self.cards.append(pygame.Rect(x, y, self.card_w, self.card_h))

        self.chosen_p1 = None
        self.chosen_p2 = None
        self.phase_p1  = True  # P1 chooses first

        # cache small previews (optional)
        self.previews: List[Optional[pygame.Surface]] = []
        for c in self.roster:
            surf = None
            if c.image_path:
                try:
                    img = pygame.image.load(get_asset_path(c.image_path)).convert_alpha()
                    # scale to small preview circle box area
                    max_w = self.card_w // 2
                    max_h = 100
                    w, h = img.get_width(), img.get_height()
                    scale = min(max_w / w, max_h / h, 1.0)
                    if scale < 1.0:
                        img = pygame.transform.smoothscale(img, (int(w*scale), int(h*scale)))
                    surf = img
                except Exception as e:
                    print(f"[warn] preview load failed for {c.name}: {e}")
            self.previews.append(surf)

    def handle_event(self, ev: pygame.event.Event):
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            mx, my = ev.pos
            # Check which card clicked
            for idx, r in enumerate(self.cards):
                if r.collidepoint(mx, my):
                    # Prevent same pick if mirror not allowed
                    if not self.phase_p1 and not self.allow_mirror and self.roster[idx] is self.chosen_p1:
                        return
                    if self.phase_p1:
                        self.chosen_p1 = self.roster[idx]
                        self.phase_p1 = False
                    else:
                        self.chosen_p2 = self.roster[idx]
                        # Switch to battle
                        self.manager.switch(
                            BattleScene(
                                self.manager,
                                self.roster,
                                self.chosen_p1,
                                self.chosen_p2,
                                self.bank,
                                self.allow_mirror,
                            )
                        )
                    return

    def update(self, dt: float):
        pass

    def draw(self, screen: pygame.Surface):
        # Header
        pygame.draw.rect(screen, PANEL, (0, 0, W, 80))
        title = pygame.font.Font(None, 40).render("Character Select", True, TEXT)
        screen.blit(title, (20, 20))

        prompt = "Player Red: choose your character" if self.phase_p1 else "Player Blue: choose your character"
        pcol   = RED if self.phase_p1 else BLUE
        screen.blit(self.font.render(prompt, True, pcol), (20, 90))

        # Cards
        for i, (cdef, rect) in enumerate(zip(self.roster, self.cards)):
            self._draw_card(screen, cdef, rect, self.previews[i])

        # Show P1 choice while P2 picks
        if self.chosen_p1 and not self.phase_p1:
            badge = self.small.render(f"P1 chose: {self.chosen_p1.name}", True, RED)
            screen.blit(badge, (20, 120))

    # ---------- helpers ----------
    def _draw_card(self, screen: pygame.Surface, cdef, rect: pygame.Rect, preview: Optional[pygame.Surface]):
        # Outer panel
        pygame.draw.rect(screen, (44, 48, 56), rect, border_radius=10)
        pygame.draw.rect(screen, (88, 92, 104), rect, width=2, border_radius=10)

        # Image/placeholder
        cx, cy = rect.x + rect.w // 2, rect.y + 70
        if preview:
            pre_rect = preview.get_rect(center=(cx, cy))
            screen.blit(preview, pre_rect.topleft)
        else:
            pygame.draw.circle(screen, cdef.color, (cx, cy), 36)

        # Name
        name = self.small.render(cdef.name, True, TEXT)
        screen.blit(name, (rect.x + (rect.w - name.get_width()) // 2, rect.y + 120))

        # Blurb
        blurb = self.tiny.render(cdef.blurb or "", True, TEXT_DIM)
        screen.blit(blurb, (rect.x + 16, rect.y + 150))

        # Attacks
        y = rect.y + 176
        for atk in cdef.attacks[:3]:
            label = f"• {atk.name} (−{atk.damage})"
            if atk.atype:
                label += f" [{atk.atype}]"
            label += f"  <{atk.grade}>"
            line = self.tiny.render(label, True, TEXT)
            screen.blit(line, (rect.x + 16, y))
            y += 20