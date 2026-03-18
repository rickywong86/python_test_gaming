import pygame
from game.core.constants import TEXT, TEXT_DIM

class Button:
    def __init__(self, rect, label, font, enabled=True):
        self.rect   = pygame.Rect(rect)
        self.label  = label
        self.font   = font
        self.enabled= enabled

    def draw(self, screen: pygame.Surface):
        mx, my = pygame.mouse.get_pos()
        hover = self.rect.collidepoint(mx, my)
        base = (48, 52, 62) if self.enabled else (42, 44, 50)
        hover_c = (62, 68, 80)
        col = hover_c if (hover and self.enabled) else base
        pygame.draw.rect(screen, col, self.rect, border_radius=8)
        txt = self.font.render(self.label, True, TEXT if self.enabled else TEXT_DIM)
        screen.blit(txt, (self.rect.x + 14, self.rect.y + (self.rect.h - txt.get_height()) // 2))

    def clicked(self, ev) -> bool:
        return self.enabled and ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and self.rect.collidepoint(ev.pos)

def draw_hp_bar(screen, x, y, w, h, hp, hp_max, color):
    pygame.draw.rect(screen, (70, 74, 84), (x, y, w, h), border_radius=6)
    ratio = 0 if hp_max <= 0 else max(0, min(1, hp / hp_max))
    if ratio > 0:
        pygame.draw.rect(screen, color, (x+2, y+2, int((w-4)*ratio), h-4), border_radius=6)