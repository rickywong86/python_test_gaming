from typing import List, Tuple, Optional
import pygame
from game.core.constants import W, H, TEXT, ACCENT, WARN, ERR
from game.ui.widgets import Button
from game.core.assets import get_asset_path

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