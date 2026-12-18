# -*- coding: utf-8 -*-
"""Точка входа 2D нуар-авиасимулятора.

УПРАВЛЕНИЕ (без символа «g»!):
  Стрелки / WASD     — тангаж и крен (нос вверх/вниз, разворот)
  Shift (левый)      — тяга вперёд   (форсаж)
  Ctrl (левый)       — тяга назад    (убрать газ)
  Space              — пушка
  B                  — сброс бомб с узлов подвески
  R                  — пуск ракеты воздух-воздух
  T                  — пуск ракеты воздух-земля (Х-29/С-24)
  Y                  — пуск крылатой ракеты (Х-55/Х-101/Х-22)
  V                  — термоловушки (АСПР)
  C                  — катапультирование (К-36) -> пилот с личным оружием
  Enter              — взлёт/посадка помогают: на ВПП просто дайте тягу
  M                  — сменить режим (в меню)
  ESC                — выход / в меню
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame

from config import (SCREEN_W, SCREEN_H, FPS, WORLD_W, GROUND_Y, CAM_LERP,
                   NOIR_BG, NOIR_LIGHT, NOIR_GRAY, NOIR_RED, NOIR_AMBER, NOIR_DARK)
from assets import Assets
from world import World
from hud import HUD
from planes import AIRPLANES


def make_fonts():
    f_big = pygame.font.SysFont("dejavusansmono,consolas", 26, bold=True)
    f = pygame.font.SysFont("dejavusansmono,consolas", 18, bold=True)
    f_small = pygame.font.SysFont("dejavusansmono,consolas", 14)
    return f_big, f, f_small


def draw_ground(surf, cam, assets, world):
    """Земля из фотографии аэродрома + runway разметка, параллакс неба."""
    # небо (параллакс 0.25)
    skyh = assets.sky.get_height()
    sy = int(cam[1] * 0.25) % skyh if skyh else 0
    for i in range(-1, 3):
        surf.blit(assets.sky, (0 - (cam[0] * 0.15) % SCREEN_W, i * skyh - sy))
    # земля
    gy = int(GROUND_Y - cam[1])
    if gy < SCREEN_H:
        for tile_x in range(-1, int(WORLD_W / assets.airfield.get_width()) + 2):
            px = tile_x * assets.airfield.get_width() - cam[0]
            if -assets.airfield.get_width() < px < SCREEN_W:
                surf.blit(assets.airfield, (int(px), gy))
        pygame.draw.rect(surf, (16, 16, 20), (0, gy + assets.airfield.get_height(),
                                              SCREEN_W, SCREEN_H))
        # ВПП у каждого аэродрома
        for team in (0, 1):
            ax = world.airfield_x(team)
            rx = ax - 320 - cam[0]
            ry = gy + assets.airfield.get_height() - 26
            if -700 < rx < SCREEN_W:
                pygame.draw.rect(surf, (34, 34, 40), (int(rx), int(ry), 640, 12))
                for dash in range(8):
                    pygame.draw.rect(surf, NOIR_GRAY,
                                     (int(rx + 20 + dash * 78), int(ry + 5), 34, 2))


class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        pygame.display.set_caption("НЕБО НОЧЬ — 2D нуар авиасимулятор")
        self.clock = pygame.time.Clock()
        self.assets = Assets((SCREEN_W, SCREEN_H))
        self.f_big, self.f, self.f_small = make_fonts()
        self.hud = HUD(self.f_big, self.f, self.f_small)
        self.state = "menu"
        self.mode = "dm2"
        self.kind_idx = 0
        self.world = None
        self.cam = [0.0, GROUND_Y - SCREEN_H]

    # ------------------------------------------------------------------
    def start(self, mode):
        self.mode = mode
        kinds = list(AIRPLANES.keys())
        self.world = World(mode=mode, player_kind=kinds[self.kind_idx % len(kinds)])
        p = self.world.player
        self.cam = [p.x - SCREEN_W / 2, GROUND_Y - SCREEN_H]
        self.state = "play"

    # ------------------------------------------------------------------
    def handle_menu(self, evs):
        keys = pygame.key.get_pressed()
        for e in evs:
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    pygame.quit(); sys.exit()
                if e.key in (pygame.K_1,):
                    self.kind_idx = (self.kind_idx - 1) % len(AIRPLANES)
                if e.key in (pygame.K_2,):
                    self.kind_idx = (self.kind_idx + 1) % len(AIRPLANES)
                if e.key == pygame.K_m:
                    self.mode = "front" if self.mode == "dm2" else "dm2"
                if e.key in (pygame.K_RETURN, pygame.K_SPACE):
                    self.start(self.mode)

    def draw_menu(self):
        s = self.screen
        s.fill(NOIR_BG)
        s.blit(self.assets.sky, (0, 0))
        dark = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        dark.fill((5, 5, 8, 175)); s.blit(dark, (0, 0))
        title = self.f_big.render("Н Е Б О   Н О Ч Ь", True, NOIR_LIGHT)
        s.blit(title, title.get_rect(center=(SCREEN_W // 2, 110)))
        sub = self.f.render("2D нуар-авиасимулятор · фронтовые бомбардировщики и штурмовики",
                            True, NOIR_GRAY)
        s.blit(sub, sub.get_rect(center=(SCREEN_W // 2, 150)))

        kinds = list(AIRPLANES.keys())
        sel = kinds[self.kind_idx]
        spec = AIRPLANES[sel]
        img = self.assets.planes[spec["sprite"]][0]
        img = pygame.transform.smoothscale(img, (min(300, img.get_width() * 2),
                                                 int(img.get_height() * 2 * min(300, img.get_width() * 2) / max(1, img.get_width()))))
        s.blit(img, img.get_rect(midright=(SCREEN_W // 2 - 40, 330)))

        x = SCREEN_W // 2 + 30
        # вооружение машины
        arm = []
        if spec["cannon"]:
            from planes import AMMO
            arm.append(AMMO[spec["cannon"]]["name"])
        for slot, key, cnt in spec["pylons"]:
            n = spec["loadout_default"].get(slot, 0)
            if n:
                from planes import AMMO
                arm.append(f"{AMMO[key]['name']} x{n}")
        tg = spec["tail_gunner"]
        y = 250
        s.blit(self.f.render("ВЫБОР БОРТА  [1] [2]", True, NOIR_AMBER), (x, y)); y += 26
        s.blit(self.f.render(spec["label"], True, NOIR_LIGHT), (x, y)); y += 24
        s.blit(self.f_small.render("Подвесное вооружение:", True, NOIR_GRAY), (x, y)); y += 18
        for a in arm:
            s.blit(self.f_small.render("  • " + a, True, NOIR_LIGHT), (x, y)); y += 16
        s.blit(self.f_small.render("Бортовой стрелок: " +
                                   (("кормовая турель " + __import__('planes').AMMO[tg]["name"])
                                    if tg else "нет (как у реального аналога)"),
                                   True, NOIR_GRAY), (x, y)); y += 18
        s.blit(self.f_small.render("Катапульт. кресло: " + spec["ejection_seat"],
                                   True, NOIR_GRAY), (x, y)); y += 26
        mode_name = "ЛИНИЯ ФРОНТА (атака/оборона, 5 мин)" if self.mode == "front" \
            else "ДВОЕ: 2 на 2 (игрок+бот против 2 ботов)"
        s.blit(self.f.render("РЕЖИМ [M]: " + mode_name, True, (70, 120, 90)),
               (SCREEN_W // 2 - 300, 470))
        s.blit(self.f.render("[ENTER] — вылет с аэродрома", True, NOIR_LIGHT),
               (SCREEN_W // 2 - 300, 500))
        help_lines = [
            "Стрелки/WASD — тангаж · Shift/Ctrl — тяга · Space — пушка",
            "B — бомбы · R — ракеты ВВ-В · T — ракеты ВВ-З · Y — крылатые · V — ловушки",
            "C — катапультирование (после приземления — личное оружие пилота)",
        ]
        for i, h in enumerate(help_lines):
            s.blit(self.f_small.render(h, True, NOIR_GRAY), (SCREEN_W // 2 - 330, 560 + i * 20))
        s.blit(self.f_small.render("ESC — выход", True, NOIR_GRAY), (12, SCREEN_H - 24))

    # ------------------------------------------------------------------
    def handle_play(self, evs):
        w = self.world
        keys = pygame.key.get_pressed()
        p = w.player
        for e in evs:
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    self.state = "menu"; return
                if p and p.alive and p.is_player:
                    if e.key == pygame.K_b:
                        p.drop_bombs(w)
                    elif e.key == pygame.K_r:
                        p.launch_missile(w, "aam")
                    elif e.key == pygame.K_t:
                        p.launch_missile(w, "rocket")
                    elif e.key == pygame.K_y:
                        p.launch_missile(w, "cruise")
                    elif e.key == pygame.K_v:
                        p.drop_flares(w)
                    elif e.key == pygame.K_c:
                        p.eject(w)
        if p and p.alive:
            pitch = 0.0
            if keys[pygame.K_UP] or keys[pygame.K_w]:
                pitch -= 1.0
            if keys[pygame.K_DOWN] or keys[pygame.K_s]:
                pitch += 1.0
            # разворот по курсу стрелками влево/вправо (в 2D side-view это тангаж тоже,
            # но добавим крен-поворот через смену heading при движении)
            if keys[pygame.K_LEFT] or keys[pygame.K_a]:
                pitch -= 0.6
            if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
                pitch += 0.6
            p.pitch_cmd = max(-1.0, min(1.0, pitch))
            thr = p.throttle
            if keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]:
                thr = min(1.0, thr + 0.9 * (1 / FPS))
            if keys[pygame.K_LCTRL] or keys[pygame.K_RCTRL]:
                thr = max(0.0, thr - 1.2 * (1 / FPS))
            p.throttle = thr
            if keys[pygame.K_SPACE]:
                p.fire_cannon(w)
        # камера
        focus = p if (p and (p.alive or p.dead_timer > 0)) else \
            (w.pilots[-1] if w.pilots else None)
        if focus:
            tx = focus.x - SCREEN_W / 2
            ty = focus.y - SCREEN_H * 0.55
            self.cam[0] += (tx - self.cam[0]) * CAM_LERP
            self.cam[1] += (ty - self.cam[1]) * CAM_LERP
        self.cam[0] = max(0, min(WORLD_W - SCREEN_W, self.cam[0]))
        self.cam[1] = max(-200, min(GROUND_Y - SCREEN_H + 180, self.cam[1]))

    # ------------------------------------------------------------------
    def draw_play(self):
        s = self.screen
        w = self.world
        cam = tuple(self.cam)
        draw_ground(s, cam, self.assets, w)
        # наземка
        for g in w.ground:
            if g.alive:
                g.draw(s, cam)
        # объекты
        for b in w.bombs:
            b.draw(s, cam)
        for sh in w.shells:
            sh.draw(s, cam)
        for pl in w.pilots:
            if pl.alive:
                pl.draw(s, cam)
        for fl in w.flare_list:
            fl.draw(s, cam)
        for m in w.missiles:
            m.draw(s, cam)
        for p in w.planes:
            p.draw(s, self.assets, cam)
        for b in w.bullets:
            b.draw(s, cam)
        for pt in w.particles:
            pt.draw(s, cam)
        for ex in w.explosions:
            ex.draw(s, cam)
        # дождь нуара
        t = w.time
        for i in range(40):
            x = int((i * 137 + t * 900) % SCREEN_W)
            y = int((i * 311 + t * 1500) % SCREEN_H)
            pygame.draw.line(s, (60, 62, 70), (x, y), (x - 3, y + 12), 1)
        self.hud.draw(s, w, cam)
        # игрок погиб (не катапультировался) — таймер респавна
        p = w.player
        if p is not None and not p.alive and not p.ejected and w.game_over is None:
            msg = self.f.render(f"РЕСПАВН через {max(0, w.player_dead_timer):.0f} с",
                                True, NOIR_RED)
            s.blit(msg, msg.get_rect(center=(SCREEN_W // 2, SCREEN_H // 2)))
        if w.game_over:
            txt, _ = w.game_over
            bg = pygame.Surface((SCREEN_W, 120), pygame.SRCALPHA)
            bg.fill((5, 5, 8, 210)); s.blit(bg, (0, SCREEN_H // 2 - 60))
            m = self.f_big.render(txt, True, NOIR_LIGHT)
            s.blit(m, m.get_rect(center=(SCREEN_W // 2, SCREEN_H // 2 - 16)))
            m2 = self.f.render("[ENTER] — в меню", True, NOIR_GRAY)
            s.blit(m2, m2.get_rect(center=(SCREEN_W // 2, SCREEN_H // 2 + 28)))
            for e in pygame.event.get(pygame.KEYDOWN):
                if e.key in (pygame.K_RETURN, pygame.K_SPACE):
                    self.state = "menu"
                if e.key == pygame.K_ESCAPE:
                    pygame.quit(); sys.exit()

    # ------------------------------------------------------------------
    def run(self):
        while True:
            evs = pygame.event.get()
            for e in evs:
                if e.type == pygame.QUIT:
                    pygame.quit(); sys.exit()
            dt = self.clock.tick(FPS) / 1000.0
            dt = min(dt, 0.05)
            if self.state == "menu":
                self.handle_menu(evs)
                self.draw_menu()
            else:
                if self.world and not self.world.game_over:
                    self.handle_play(evs)
                    self.world.update(dt)
                self.draw_play()
            pygame.display.flip()


if __name__ == "__main__":
    Game().run()
