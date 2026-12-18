# -*- coding: utf-8 -*-
"""Наземные сущности: ПВО аэродрома, артиллерия, танки, пехота."""
import math
import random
import pygame

from config import GROUND_Y, WORLD_W, TEAM_COLORS, NOIR_GRAY, NOIR_LIGHT, NOIR_RED
from entities import Bullet, Missile, Particle, clamp, angle_diff


class AAA:
    """Зенитная артиллерия аэродрома — уничтожает самолёты противника."""
    def __init__(self, x, team):
        self.x = x; self.y = GROUND_Y - 12
        self.team = team
        self.hp = 120.0
        self.alive = True
        self.cooldown = random.uniform(0, 1.0)
        self.barrel_ang = -math.pi / 2
        self.hw, self.hh = 26, 18
        self.kind_name = "ЗИУ-23-2 (ПВО)"

    def update(self, dt, world):
        self.cooldown -= dt
        # цель — вражеский самолёт в радиусе
        tgt = None
        for p in world.planes:
            if p.alive and p.team != self.team and not p.on_ground:
                d = math.hypot(p.x - self.x, p.y - self.y)
                if d < world.aaa_range:
                    tgt = p; break
        if tgt is None:
            for m in world.missiles:   # ПВО сбивает и вражеские ракеты (как АРГС/ЗСУ)
                if m.team != self.team:
                    d = math.hypot(m.x - self.x, m.y - self.y)
                    if d < world.aaa_range * 0.7:
                        tgt = m; break
        if tgt:
            self.barrel_ang = math.atan2(tgt.y - self.y, tgt.x - self.x)
            if self.cooldown <= 0:
                self.cooldown = world.aaa_rof
                lead = 0.35
                px = tgt.x + getattr(tgt, "vx", 0) * lead
                py = tgt.y + getattr(tgt, "vy", 0) * lead
                a = math.atan2(py - self.y, px - self.x) + random.uniform(-0.09, 0.09)
                spd = 1250
                spec = dict(dmg=7, rof=0, life=1.4, size=3, tracer=(250, 210, 130))
                world.bullets.append(Bullet(self.x, self.y - 14, math.cos(a) * spd,
                                            math.sin(a) * spd, spec, self.team))
                world.sound("aaa")
        return self.alive

    def hit(self, dmg, world, missile=False):
        self.hp -= dmg
        if self.hp <= 0 and self.alive:
            self.alive = False
            world.explode(self.x, self.y, 70, 0, self.team, ground=True)
            world.add_kill_log(f"ПВО {TEAM_NAME(self.team)} уничтожено")

    def draw(self, surf, cam):
        sx, sy = int(self.x - cam[0]), int(self.y - cam[1])
        col = TEAM_COLORS[self.team]
        pygame.draw.rect(surf, (48, 48, 54), (sx - 22, sy - 2, 44, 14))          # корпус
        pygame.draw.circle(surf, (30, 30, 34), (sx - 14, sy + 12), 6)
        pygame.draw.circle(surf, (30, 30, 34), (sx + 14, sy + 12), 6)
        pygame.draw.rect(surf, col, (sx - 8, sy - 10, 16, 9))                     # турель
        bl = 22
        pygame.draw.line(surf, NOIR_GRAY, (sx, sy - 8),
                         (sx + math.cos(self.barrel_ang) * bl, sy - 8 + math.sin(self.barrel_ang) * bl), 3)


def SAM_range_default():
    return 2200


class SAM:
    """ЗРК аэродрома — ракеты по дальним целям."""
    def __init__(self, x, team):
        self.x = x; self.y = GROUND_Y - 10
        self.team = team
        self.hp = 90
        self.alive = True
        self.cooldown = random.uniform(0, 4)
        self.hw, self.hh = 30, 16
        self.kind_name = "С-125 «Нева» (ЗРК)"

    def update(self, dt, world):
        self.cooldown -= dt
        if self.cooldown > 0:
            return True
        tgt = None
        for p in world.planes:
            if p.alive and p.team != self.team and not p.on_ground:
                d = math.hypot(p.x - self.x, p.y - self.y)
                if d < world.sam_range:
                    tgt = p; break
        if tgt:
            self.cooldown = world.sam_rof
            spec = dict(kind="aam", name="5В27", dmg=80, speed=700, life=7.0, seek=2.4,
                        boresight=False, size=(20, 6))
            m = Missile(self.x, self.y - 20, 0, -260, "SA5", spec, self.team, self)
            m.ground_target = False
            world.missiles.append(m)
            world.sound("sam")
        return self.alive

    def hit(self, dmg, world, missile=False):
        self.hp -= dmg
        if self.hp <= 0 and self.alive:
            self.alive = False
            world.explode(self.x, self.y, 80, 0, self.team, ground=True)
            world.add_kill_log(f"ЗРК {TEAM_NAME(self.team)} уничтожен")

    def draw(self, surf, cam):
        sx, sy = int(self.x - cam[0]), int(self.y - cam[1])
        col = TEAM_COLORS[self.team]
        pygame.draw.rect(surf, (44, 44, 50), (sx - 28, sy - 4, 56, 14))
        pygame.draw.rect(surf, col, (sx - 20, sy - 18, 8, 16), 2)
        pygame.draw.rect(surf, col, (sx + 4, sy - 22, 22, 6))   # направляющие ракет
        for i in range(3):
            pygame.draw.circle(surf, (28, 28, 32), (sx - 20 + i * 18, sy + 11), 5)


class Artillery:
    """Артиллерийская батарея обороняющихся — обстреливает район высадки и технику."""
    def __init__(self, x, team):
        self.x = x; self.y = GROUND_Y - 10
        self.team = team
        self.hp = 160
        self.alive = True
        self.cooldown = random.uniform(1, 5)
        self.hw, self.hh = 30, 16
        self.kind_name = "152-мм МЛ-20 (артиллерия)"

    def update(self, dt, world):
        self.cooldown -= dt
        if self.cooldown <= 0:
            # стреляет по вражеской наземной технике
            tgt = None
            for g in world.ground_units():
                if g.alive and g.team != self.team and isinstance(g, (Tank, Infantry)):
                    tgt = g; break
            if tgt is None:
                for pl in world.pilots:
                    if pl.alive and pl.team != self.team:
                        tgt = pl; break
            if tgt and abs(tgt.x - self.x) < 2600:
                self.cooldown = random.uniform(2.6, 4.2)
                shell = Shell(self.x, self.y - 16, tgt.x, tgt.y, self.team, dmg=45)
                world.shells.append(shell)
                world.sound("artillery")
            else:
                self.cooldown = 1.0
        return self.alive

    def hit(self, dmg, world, missile=False):
        self.hp -= dmg
        if self.hp <= 0 and self.alive:
            self.alive = False
            world.explode(self.x, self.y, 95, 0, self.team, ground=True)
            world.artillery_destroyed(self.team)
            world.add_kill_log(f"Артиллерийская батарея {TEAM_NAME(self.team)} уничтожена!")

    def draw(self, surf, cam):
        sx, sy = int(self.x - cam[0]), int(self.y - cam[1])
        col = TEAM_COLORS[self.team]
        pygame.draw.rect(surf, (50, 48, 44), (sx - 26, sy - 2, 52, 12))
        pygame.draw.line(surf, NOIR_GRAY, (sx - 6, sy - 4), (sx + 24, sy - 26), 4)  # ствол
        pygame.draw.circle(surf, (26, 26, 30), (sx - 16, sy + 10), 7)
        pygame.draw.circle(surf, (26, 26, 30), (sx + 12, sy + 10), 7)
        pygame.draw.rect(surf, col, (sx - 26, sy - 2, 52, 3))


class Shell:
    """Снаряд полевой артиллерии (баллистическая дуга)."""
    def __init__(self, x0, y0, tx, ty, team, dmg=45):
        self.x, self.y = x0, y0
        self.tx, self.ty = tx, ty
        self.team = team
        self.dmg = dmg
        t = 1.6
        self.vx = (tx - x0) / t
        self.vy = (ty - y0) / t - 0.5 * 260 * t
        self.grav = 260.0

    def update(self, dt, world):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += self.grav * dt
        if self.y >= GROUND_Y - 6 or (self.vy > 0 and abs(self.x - self.tx) < 40):
            world.explode(self.x, min(self.y, GROUND_Y), 70, self.dmg, self.team, ground=True)
            return False
        return True

    def draw(self, surf, cam):
        sx, sy = int(self.x - cam[0]), int(self.y - cam[1])
        pygame.draw.circle(surf, (200, 190, 150), (sx, sy), 3)


class Tank:
    def __init__(self, x, team, advancing=False):
        self.x = x; self.y = GROUND_Y - 16
        self.team = team
        self.hp = 260
        self.alive = True
        self.speed = 46
        self.cooldown = random.uniform(0, 2)
        self.advancing = advancing     # танк десанта нападающих
        self.hw, self.hh = 34, 20
        self.kind_name = "Т-34-85"

    def update(self, dt, world):
        if self.advancing:
            # идёт к аэродрому обороняющихся (цель справа для нападающих)
            goal = world.airfield_x(1 - self.team)
            self.x += math.copysign(self.speed, goal - self.x) * dt
            if abs(self.x - goal) < 200:
                world.front_capture_progress(self.team)
        # огонь по вражеской наземке
        self.cooldown -= dt
        if self.cooldown <= 0:
            tgt = None
            for g in world.ground_units():
                if g.alive and g.team != self.team and abs(g.x - self.x) < 900:
                    tgt = g; break
            if tgt:
                self.cooldown = 2.4
                a = math.atan2(tgt.y - self.y, tgt.x - self.x)
                spec = dict(dmg=30, rof=0, life=1.2, size=4, tracer=(250, 230, 160))
                world.bullets.append(Bullet(self.x, self.y - 10, math.cos(a) * 800,
                                            math.sin(a) * 800, spec, self.team))
        return self.alive

    def hit(self, dmg, world, missile=False):
        self.hp -= dmg * 0.75      # броня
        if self.hp <= 0 and self.alive:
            self.alive = False
            world.explode(self.x, self.y, 85, 0, self.team, ground=True)
            world.add_kill_log(f"Танк {TEAM_NAME(self.team)} подбит")

    def draw(self, surf, cam):
        sx, sy = int(self.x - cam[0]), int(self.y - cam[1])
        col = TEAM_COLORS[self.team]
        face = 1 if (self.advancing and world.airfield_x(1 - self.team) > self.x) or not self.advancing else -1
        pygame.draw.rect(surf, (46, 46, 52), (sx - 30, sy + 2, 60, 10))       # гусеницы
        pygame.draw.rect(surf, (60, 60, 66), (sx - 24, sy - 8, 48, 12))       # корпус
        pygame.draw.rect(surf, col, (sx - 10, sy - 16, 20, 9))                # башня
        pygame.draw.line(surf, NOIR_GRAY, (sx, sy - 12), (sx + face * 30, sy - 13), 3)


class Infantry:
    """Пехота десанта нападающих."""
    def __init__(self, x, team, advancing=False):
        self.x = x; self.y = GROUND_Y - 10
        self.team = team
        self.hp = 40
        self.alive = True
        self.speed = 30
        self.cooldown = random.uniform(0, 1.5)
        self.advancing = advancing
        self.facing = 1
        self.hw, self.hh = 8, 16
        self.kind_name = "Пехота"

    def update(self, dt, world):
        if self.advancing:
            goal = world.airfield_x(1 - self.team)
            d = goal - self.x
            self.facing = math.copysign(1, d)
            self.x += self.facing * self.speed * dt
            if abs(d) < 160:
                world.front_capture_progress(self.team)
        self.cooldown -= dt
        if self.cooldown <= 0:
            e = world.nearest_enemy_unit(self.x, self.y, self.team, 380)
            if e:
                self.cooldown = random.uniform(0.8, 1.6)
                a = math.atan2(e.y - self.y, e.x - self.x) + random.uniform(-0.08, 0.08)
                spec = dict(dmg=6, rof=0, life=0.8, size=2, tracer=(230, 220, 170))
                world.bullets.append(Bullet(self.x, self.y - 8, math.cos(a) * 850,
                                            math.sin(a) * 850, spec, self.team))
        return self.alive

    def hit(self, dmg, world, missile=False):
        self.hp -= dmg
        if self.hp <= 0 and self.alive:
            self.alive = False
            world.add_kill_log(f"Пехота {TEAM_NAME(self.team)} losses")

    def draw(self, surf, cam):
        sx, sy = int(self.x - cam[0]), int(self.y - cam[1])
        col = TEAM_COLORS[self.team]
        pygame.draw.line(surf, col, (sx, sy - 8), (sx, sy + 6), 3)
        pygame.draw.circle(surf, NOIR_LIGHT, (sx, sy - 11), 3)
        pygame.draw.line(surf, NOIR_GRAY, (sx, sy - 4), (sx + self.facing * 8, sy - 6), 2)


TEAM_NAMES = {0: "синие", 1: "красные"}


def TEAM_NAME(t):
    return TEAM_NAMES.get(t, "?")
