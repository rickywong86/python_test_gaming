from abc import ABC, abstractmethod
import pygame

class Scene(ABC):
    def __init__(self, manager: "SceneManager"):
        self.manager = manager

    def enter(self):  # optional hook
        pass

    @abstractmethod
    def handle_event(self, ev: pygame.event.Event): ...

    @abstractmethod
    def update(self, dt: float): ...

    @abstractmethod
    def draw(self, screen: pygame.Surface): ...

    def exit(self):  # optional hook
        pass

class SceneManager:
    def __init__(self):
        self.current: Scene | None = None

    def switch(self, next_scene: Scene):
        if self.current:
            self.current.exit()
        self.current = next_scene
        self.current.enter()

    def handle_event(self, ev): 
        if self.current: self.current.handle_event(ev)

    def update(self, dt: float):
        if self.current: self.current.update(dt)

    def draw(self, screen):
        if self.current: self.current.draw(screen)