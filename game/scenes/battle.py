import pygame
from typing import List, Dict
from game.core.scene import Scene
from game.core.constants import W, H, PANEL, TEXT, RED, BLUE, QUIZ_SECONDS
from game.models.character import Fighter, CharacterDef
from game.ui.widgets import Button, draw_hp_bar
from game.ui.quiz_modal import QuizModal
from game.services.questions_picker import pick_question_for_grade

class BattleScene(Scene):
    def __init__(self, manager, roster, chosen_p1, chosen_p2, bank, allow_mirror):
        super().__init__(manager)
        self.roster = roster
        self.bank   = bank
        self.chosen_p1 = chosen_p1
        self.chosen_p2 = chosen_p2
        self.allow_mirror = allow_mirror

    def enter(self):
        self.font  = pygame.font.Font(None, 34)
        self.small = pygame.font.Font(None, 28)
        self.tiny  = pygame.font.Font(None, 22)

        # Fighters: P1 normal, P2 mirrored
        self.p1 = Fighter(self.chosen_p1, x=220,     y=H//2 - 20, mirror=False)
        self.p2 = Fighter(self.chosen_p2, x=W-220,   y=H//2 - 20, mirror=True)
        self.p1.load_visuals(); self.p2.load_visuals()

        self.current_p1 = True
        self.quiz = QuizModal(self.font, self.small)
        self.pending_damage = 0
        self.last_result_text = ""
        self.result_timer = 0.0
        self.phase = "choose"  # choose | quiz | resolve | gameover

        self.btn_a = Button((40,  H-120, 300, 46), "Attack A", self.font)
        self.btn_b = Button((360, H-120, 300, 46), "Attack B", self.font)
        self.btn_again = Button((W//2-200, H//2+10, 200, 46), "Play Again", self.font)
        self.btn_quit  = Button((W//2+ 20, H//2+10, 160, 46), "Quit", self.font)

    def handle_event(self, ev: pygame.event.Event):
        if self.phase == "quiz":
            res = self.quiz.handle_event(ev)
            if res is not None:
                self._resolve(res)
            return

        if self.phase == "choose" and ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            atk1, atk2 = self._current_attacks()
            if self.btn_a.clicked(ev):
                self._open_quiz(atk1)
            elif self.btn_b.clicked(ev):
                self._open_quiz(atk2)

        if self.phase == "gameover" and ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            if self.btn_again.clicked(ev):
                from game.scenes.landing import LandingScene
                self.manager.switch(LandingScene(self.manager))
            elif self.btn_quit.clicked(ev):
                pygame.event.post(pygame.event.Event(pygame.QUIT))

    def update(self, dt: float):
        # animate
        self.p1.update_animation(dt); self.p2.update_animation(dt)

        if self.phase == "quiz":
            self.quiz.update(dt)
            auto = self.quiz.pending_timeout_result()
            if auto is not None:  # time's up → False
                self._resolve(False)

        if self.phase == "resolve":
            self.result_timer -= dt
            if self.result_timer <= 0:
                if not self.p1.alive() or not self.p2.alive():
                    self.phase = "gameover"
                else:
                    self.current_p1 = not self.current_p1
                    self.last_result_text = ""
                    self.phase = "choose"

    def draw(self, screen: pygame.Surface):
        pygame.draw.rect(screen, PANEL, (0, 0, W, 80))
        # Names + HP + fighters
        self.p1.draw(screen); self.p2.draw(screen)
        screen.blit(self.small.render(self.chosen_p1.name, True, TEXT), (self.p1.x-40, self.p1.y-84))
        screen.blit(self.small.render(self.chosen_p2.name, True, TEXT), (self.p2.x-40, self.p2.y-84))
        draw_hp_bar(screen, self.p1.x-90, self.p1.y+60, 180, 14, self.p1.hp, self.chosen_p1.base_hp, self.p1.color)
        draw_hp_bar(screen, self.p2.x-90, self.p2.y+60, 180, 14, self.p2.hp, self.chosen_p2.base_hp, self.p2.color)

        if self.phase == "choose":
            atk1, atk2 = self._current_attacks()
            self.btn_a.label = f"{atk1.name} (−{atk1.damage}) [{atk1.grade}]"
            self.btn_b.label = f"{atk2.name} (−{atk2.damage}) [{atk2.grade}]"
            self.btn_a.enabled = self.btn_b.enabled = True
            self.btn_a.draw(screen); self.btn_b.draw(screen)

        if self.phase == "resolve":
            toast = pygame.font.Font(None, 36).render(self.last_result_text, True, (120,220,140) if "Correct" in self.last_result_text else (230,80,80))
            screen.blit(toast, ((W - toast.get_width()) // 2, 20))

        if self.phase == "quiz":
            self.quiz.draw(screen)

        if self.phase == "gameover":
            # dim panel + two buttons (draw like before)
            self.btn_again.draw(screen); self.btn_quit.draw(screen)

    # ---- helpers ----
    def _current_attacks(self):
        char = self.chosen_p1 if self.current_p1 else self.chosen_p2
        atks = char.attacks or []
        if len(atks) == 0:
            from game.models.character import Attack
            atks = [Attack("Fallback",5,"basic","easy"), Attack("Fallback+",7,"basic","easy")]
        elif len(atks) == 1:
            atks = [atks[0], atks[0]]
        return atks[0], atks[1]

    def _open_quiz(self, atk):
        q, opts, img = pick_question_for_grade(atk.grade, self.manager.current.bank) if hasattr(self.manager.current,'bank') else (None,None,None)
        # If scene manager didn’t carry bank, just use self.bank:
        if q is None:
            q, opts, img = pick_question_for_grade(atk.grade, self.bank)
        self.pending_damage = atk.damage
        self.quiz.open(q, opts, seconds=15, image_path=img)  # import QUIZ_SECONDS if preferred
        self.phase = "quiz"

    def _resolve(self, is_correct: bool):
        tgt = self.p2 if self.current_p1 else self.p1
        dmg = self.pending_damage if is_correct else 0
        tgt.hp = max(0, tgt.hp - dmg)
        self.last_result_text = (f"Correct! -{dmg} HP" if is_correct else "Wrong! Attack missed.")
        self.phase = "resolve"
        self.result_timer = 1.2