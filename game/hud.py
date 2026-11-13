# -*- coding: utf-8 -*-
"""HUD нуар-стиля: приборы, радар, панель подвесного вооружения, журнал событий."""
import math
import pygame

from config import (SCREEN_W, SCREEN_H, GROUND_Y, PX_PER_M, RADAR_RANGE, RADAR_SIZE,
                   TEAM_COLORS, NOIR_GRAY, NOIR_LIGHT, NOIR_AMBER, NOIR_GREEN_DIM,
                   NOIR_RED, NOIR_DARK, ARTILLERY_COUNT)
from planes import AMMO, AIRPLANES


class HUD:
    def __init__(self, font_big, font, font_small):
        self.f = font
        self.fb = font_big
        self.fs = font_small
        # виньетка нуар
        self.vignette = self._make_vignette()

    def _make_vignette(self):
        v = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        cx, cy = SCREEN_W / 2, SCREEN_H / 2
        maxd = math.hypot(cx, cy)
        step = 8
        for r in range(int(maxd), int(maxd * 0.55), -step):
            t = (r - maxd * 0.55) / (maxd * 0.45)
            a = int(165 * (t ** 1.6))
            pygame.draw.circle(v, (0, 0, 0, a), (int(cx), int(cy)), r, 30)
        return v

    # ------------------------------------------------------------------
    def draw(self, surf, world, cam):
        p = world.player
        if p is not None and p.alive:
            self._flight_instruments(surf, p)
            self._weapons_panel(surf, p)
        self._radar(surf, world, cam)
        self._log(surf, world)
        if world.mode == "front":
            self._front_status(surf, world)
        surf.blit(self.vignette, (0, 0))
        # киношная зернь/царапина
        if int(world.time * 2) % 7 == 0:
            x = int((math.sin(world.time * 13.7) * 0.5 + 0.5) * SCREEN_W)
            pygame.draw.line(surf, (40, 40, 46), (x, 0), (x + 3, SCREEN_H), 1)

    # ------------------------------------------------------------------
    def _flight_instruments(self, surf, p):
        """Приборная доска внизу слева: скорость, высота, газ, тангаж, перегрузка."""
        base = pygame.Surface((250, 120), pygame.SRCALPHA)
        base.fill((10, 10, 14, 200))
        pygame.draw.rect(base, NOIR_DARK, (0, 0, 250, 120), 2)
        v_kmh = int(p.speed() * 3.6 / 1.4)
        alt_m = int(max(0, (GROUND_Y - p.y)) / PX_PER_M)
        # скорость
        c = NOIR_AMBER if p.stalling else NOIR_LIGHT
        txt = self.fs.render(f"СКОРОСТЬ {v_kmh} км/ч", True, c)
        base.blit(txt, (10, 8))
        bar_w = clampf(v_kmh / 1400.0, 0, 1)
        pygame.draw.rect(base, (60, 60, 66), (10, 26, 230, 8))
        pygame.draw.rect(base, c, (10, 26, int(230 * bar_w), 8))
        # высота
        base.blit(self.fs.render(f"ВЫСОТА {alt_m} м", True, NOIR_LIGHT), (10, 40))
        pygame.draw.rect(base, (60, 60, 66), (10, 58, 230, 8))
        pygame.draw.rect(base, NOIR_GREEN_DIM, (10, 58, int(230 * clampf(alt_m / 1200.0, 0, 1)), 8))
        # тяга
        base.blit(self.fs.render("ТЯГА", True, NOIR_GRAY), (10, 72))
        pygame.draw.rect(base, (60, 60, 66), (60, 74, 180, 8))
        pygame.draw.rect(base, (200, 120, 60), (60, 74, int(180 * p.throttle), 8))
        # перегрузка
        gcol = NOIR_RED if p.g_loaded > 6 else NOIR_LIGHT
        base.blit(self.fs.render(f"ПЕРЕГРУЗКА {p.g_loaded:.1f}", True, gcol), (10, 90))
        # режим
        mode = "ЗЕМЛЯ" if p.on_ground else ("СВАЛИВАНИЕ" if p.stalling else "ПОЛЁТ")
        mcol = NOIR_RED if p.stalling and not p.on_ground else NOIR_GRAY
        base.blit(self.fs.render(mode, True, mcol), (150, 90))
        # HP
        hpw = int(100 * max(0, p.hp) / p.max_hp)
        pygame.draw.rect(base, (70, 30, 34), (140, 90, 100, 8))
        pygame.draw.rect(base, (120, 130, 140), (140, 90, hpw, 8))
        surf.blit(base, (14, SCREEN_H - 134))

    # ------------------------------------------------------------------
    def _weapons_panel(self, surf, p):
        """Система подвесного вооружения: узлы и боезапас."""
        w, h = 260, 128
        panel = pygame.Surface((w, h), pygame.SRCALPHA)
        panel.fill((10, 10, 14, 205))
        pygame.draw.rect(panel, NOIR_DARK, (0, 0, w, h), 2)
        panel.blit(self.fs.render("ПОДВЕСНОЕ ВООРУЖЕНИЕ", True, NOIR_AMBER), (10, 6))
        y = 26
        rows = []
        if p.spec["cannon"]:
            rows.append(("Пушка " + AMMO[p.spec["cannon"]]["name"], str(p.gun_ammo), "F"))
        for slot, label in (("aam", "РАКЕТЫ ВВ-В"), ("rocket", "РАКЕТЫ ВВ-З"),
                            ("cruise", "КР РАКЕТЫ"), ("bomb", "БОМБЫ")):
            load = p.pylon_load.get(slot)
            if load is None:
                continue
            names = sorted({AMMO[k]["name"] for k in load}) or ["—"]
            rows.append((label + ": " + "/".join(names), f"x{len(load)}",
                         {"aam": "R", "rocket": "T", "cruise": "Y", "bomb": "B"}[slot]))
        for i, (name, cnt, key) in enumerate(rows[:5]):
            col = NOIR_LIGHT if cnt != "x0" else (70, 70, 76)
            panel.blit(self.fs.render(f"[{key}] {name}", True, col), (10, y + i * 18))
            panel.blit(self.fs.render(cnt, True, col), (w - 46, y + i * 18))
        # бортовой стрелок
        tg = p.spec["tail_gunner"]
        st = ("Турель " + AMMO[tg]["name"]) if tg else "Бортового стрелка нет"
        sc = NOIR_GREEN_DIM if tg else (90, 70, 70)
        panel.blit(self.fs.render(st, True, sc), (10, h - 18))
        surf.blit(panel, (14, SCREEN_H - 272))

    # ------------------------------------------------------------------
    def _radar(self, surf, world, cam):
        """Радар: самолёты противника и ЕГО ракеты (и союзники)."""
        cx = SCREEN_W - RADAR_SIZE // 2 - 24
        cy = RADAR_SIZE // 2 + 24
        R = RADAR_SIZE // 2
        disc = pygame.Surface((RADAR_SIZE + 8, RADAR_SIZE + 8), pygame.SRCALPHA)
        pygame.draw.circle(disc, (8, 12, 10, 215), (disc.get_width() // 2, disc.get_height() // 2), R)
        oc = (disc.get_width() // 2, disc.get_height() // 2)
        for rr in (R * 0.33, R * 0.66):
            pygame.draw.circle(disc, (30, 55, 40, 255), oc, int(rr), 1)
        pygame.draw.line(disc, (30, 55, 40), (oc[0] - R, oc[1]), (oc[0] + R, oc[1]), 1)
        pygame.draw.line(disc, (30, 55, 40), (oc[0], oc[1] - R), (oc[0], oc[1] + R), 1)
        # развёртка
        sweep = (world.time * 1.6) % (2 * math.pi)
        n = pygame.math.Vector2(math.cos(sweep), math.sin(sweep))
        end = (oc[0] + n.x * R, oc[1] + n.y * R)
        pygame.draw.line(disc, (90, 160, 110), oc, end, 2)
        ref = world.player if world.player and world.player.alive else None
        rx, ry = (ref.x, ref.y) if ref else (cam[0] + SCREEN_W / 2, cam[1] + SCREEN_H / 2)
        scale = R / RADAR_RANGE
        # цели
        for p in world.planes:
            if not p.alive or (ref and p is ref):
                continue
            dx, dy = (p.x - rx) * scale, (p.y - ry) * scale
            if math.hypot(dx, dy) > R - 4:
                continue
            col = TEAM_COLORS[p.team]
            pos = (int(oc[0] + dx), int(oc[1] + dy))
            if p.team == (ref.team if ref else 0):
                pygame.draw.circle(disc, (*col, 255), pos, 3)
            else:
                pygame.draw.circle(disc, col, pos, 4)
                pygame.draw.circle(disc, (255, 90, 90), pos, 6, 1)
        # вражеские ракеты — красные точки с вспышкой (опасность)
        blink = int(world.time * 8) % 2
        for m in world.missiles:
            if ref and m.team == ref.team:
                continue
            dx, dy = (m.x - rx) * scale, (m.y - ry) * scale
            if math.hypot(dx, dy) > R - 4:
                continue
            pos = (int(oc[0] + dx), int(oc[1] + dy))
            pygame.draw.circle(disc, (255, 60, 60) if blink else (200, 40, 40), pos, 2)
        # свои ракеты — тускло-зелёные
        for m in world.missiles:
            if ref and m.team != ref.team:
                continue
            dx, dy = (m.x - rx) * scale, (m.y - ry) * scale
            if math.hypot(dx, dy) > R - 4:
                continue
            pygame.draw.circle(disc, (110, 170, 120), (int(oc[0] + dx), int(oc[1] + dy)), 2)
        # наземные цели ПВО/аэродромы
        for g in world.ground:
            if isinstance(g, (AAA_stub,)) or not getattr(g, "alive", True):
                pass
            if not getattr(g, "alive", True):
                continue
            if type(g).__name__ in ("Artillery", "SAM", "AAA"):
                dx, dy = (g.x - rx) * scale, (g.y - ry) * scale
                if math.hypot(dx, dy) > R - 4:
                    continue
                col = TEAM_COLORS[g.team]
                pygame.draw.rect(disc, col, (int(oc[0] + dx) - 2, int(oc[1] + dy) - 2, 4, 4))
        # центр — вы
        if ref:
            ang = -math.degrees(ref.heading)
            ar = pygame.Surface((12, 12), pygame.SRCALPHA)
            pygame.draw.polygon(ar, NOIR_LIGHT, [(6, 0), (11, 11), (6, 8), (1, 11)])
            arr = pygame.transform.rotate(ar, ang)
            disc.blit(arr, arr.get_rect(center=oc))
        surf.blit(disc, (cx - oc[0], cy - oc[1]))
        surf.blit(self.fs.render("РАДАР", True, NOIR_GREEN_DIM), (cx - R, cy + R + 4))
        # предупреждение о захвате ГСН
        danger = any(m.target is ref for m in world.missiles if ref)
        if danger and blink:
            msg = self.fb.render("! РАКЕТА! ОТБЕЙНЫЕ СВЫШКИ !", True, NOIR_RED)
            surf.blit(msg, msg.get_rect(midbottom=(SCREEN_W // 2, SCREEN_H - 150)))

    # ------------------------------------------------------------------
    def _log(self, surf, world):
        y = 12
        for t, text in world.log[-5:]:
            if world.time - t < 6:
                s = self.fs.render(text, True, (170, 170, 178))
                bg = pygame.Surface((s.get_width() + 8, 18), pygame.SRCALPHA)
                bg.fill((8, 8, 12, 150))
                surf.blit(bg, (12, y - 2))
                surf.blit(s, (16, y))
                y += 20

    def _front_status(self, surf, world):
        panel = pygame.Surface((330, 92), pygame.SRCALPHA)
        panel.fill((10, 10, 14, 200))
        pygame.draw.rect(panel, NOIR_DARK, (0, 0, 330, 92), 2)
        mins = max(0, int(world.front_time)) 
        t = f"{mins // 60}:{mins % 60:02d}"
        alive_art = sum(1 for g in world.ground if type(g).__name__ == "Artillery" and g.alive)
        destroyed = ARTILLERY_COUNT - alive_art
        panel.blit(self.fs.render(f"ЛИНИЯ ФРОНТА   ВРЕМЯ {t}", True, NOIR_AMBER), (10, 6))
        panel.blit(self.fs.render(f"Артиллерия обороны: уничтожено {destroyed}/{ARTILLERY_COUNT}",
                                  True, NOIR_LIGHT), (10, 26))
        st = "десант высажен" if world.landed else "ждём подавления артиллерии (нужно >=2)"
        panel.blit(self.fs.render("Дecaнт: " + st, True,
                                  NOIR_GREEN_DIM if world.landed else NOIR_GRAY), (10, 46))
        pygame.draw.rect(panel, (60, 60, 66), (10, 68, 310, 10))
        pygame.draw.rect(panel, NOIR_RED, (10, 68, int(310 * min(1, world.capture)), 10))
        panel.blit(self.fs.render("захват аэродрома обороняющихся", True, (120, 120, 128)), (120, 66))
        surf.blit(panel, (SCREEN_W // 2 - 165, 10))


def clampf(v, a, b):
    return max(a, min(b, v))


class AAA_stub:
    pass
