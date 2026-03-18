import asyncio
import pygame
from game.core.scene import SceneManager
from game.core.constants import W, H, BG, FPS
from game.scenes.landing import LandingScene

async def main():
    pygame.init()
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("Quiz Duel")

    clock = pygame.time.Clock()
    manager = SceneManager()
    manager.switch(LandingScene(manager))  # first scene

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            manager.handle_event(ev)

        manager.update(dt)
        screen.fill(BG)
        manager.draw(screen)
        pygame.display.flip()

        # critical for pygbag (browser scheduling)
        await asyncio.sleep(0)

    pygame.quit()

if __name__ == "__main__":
    asyncio.run(main())