# -*- coding: utf-8 -*-
"""Игровые сущности: самолёты (физика), боеприпасы, пехота, ПВО, артиллерия, эффекты."""
import math
import random
import pygame

from config import (WORLD_W, WORLD_H, GROUND_Y, PX_PER_M, STALL_SPEED_FACTOR,
                   MAX_SPEED_FACTOR, TEAM_COLORS, NOIR_GRAY, NOIR_RED, NOIR_LIGHT,
                   NOIR_AMBER, NOIR_SILVER)
from planes import AIRPLANES, AMMO, PILOT_WEAPONS, PILOT_LOADOUT


def clamp(v, a, b):
    return max(a, min(b, v))


def angle_diff(a, b):
    d = (a - b + math.pi) % (2 * math.pi) - math.pi
    return d


# ======================================================================
# БОЕПРИПАСЫ
# ======================================================================
class Bullet:
    """Пушечный снаряд / трассер."""
    def __init__(self, x, y, vx, vy, spec, team, dmg=None):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.team = team
        self.dmg = dmg if dmg is not None else spec["dmg"]
        self.life = spec["life"]
        self.size = spec.get("size", 3)
        self.color = spec.get("tracer", NOIR_AMBER)
        self.kind = "gun"

    def update(self, dt, world):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 140 * dt      # лёгкое падение
        self.life -= dt
        return self.life > 0 and 0 <= self.x <= WORLD_W and self.y < GROUND_Y + 40

    def draw(self, surf, cam):
        sx, sy = self.x - cam[0], self.y - cam[1]
        l = 0.016
        pygame.draw.line(surf, self.color, (sx, sy), (sx - self.vx * l, sy - self.vy * l), self.size)


class Missile:
    """Ракета: аам с ГСН по самолётам; крылатая/класс «воздух-земля» — по наземным целям."""
    def __init__(self, x, y, vx, vy, key, spec, team, shooter):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.key, self.spec = key, spec
        self.team = team
        self.target = None
        self.life = spec["life"]
        self.speed = spec["speed"]
        self.seek = spec.get("seek", 2.0)
        self.dmg = spec["dmg"]
        self.ground_target = bool(spec.get("ground"))
        self.boresight = spec.get("boresight", True)
        self.w = spec["size"][0]; self.h = spec["size"][1]
        self.smoke_t = 0
        self.fuel_boost = 0.6   # разгон после пуска
        self.shooter = shooter

    def acquire(self, world):
        sp = self.spec
        if self.ground_target:
            best, bd = None, 1e18
            for g in world.ground_units():
                if g.team != self.team and g.alive:
                    d = math.hypot(g.x - self.x, g.y - self.y)
                    if d < bd:
                        best, bd = g, d
            self.target = best
        else:
            rng = 1500 if self.boresight else 2600
            best, bd = None, 1e18
            for p in world.planes:
                if p.alive and p.team != self.team:
                    # ИК-ГСН Р-60 видит только в секторе носовой полусферы
                    ang = math.atan2(p.y - self.y, p.x - self.x)
                    if self.boresight and abs(angle_diff(ang, math.atan2(self.vy, self.vx))) > 1.1:
                        continue
                    d = math.hypot(p.x - self.x, p.y - self.y)
                    if d < rng and d < bd:
                        best, bd = p, d
            if best:
                self.target = best

    def update(self, dt, world):
        self.acquire(world)
        self.fuel_boost -= dt
        spd = self.speed * (0.45 if self.fuel_boost > 0 else 1.0)
        cur = math.atan2(self.vy, self.vx)
        if self.target:
            tx = self.target.x + self.target.vx * 0.35
            ty = self.target.y + self.target.vy * 0.35
            want = math.atan2(ty - self.y, tx - self.x)
            turn = clamp(angle_diff(want, cur), -self.seek * dt, self.seek * dt)
            cur += turn
        elif self.ground_target and self.key in ("X55", "X101"):
            # крылатая ракета идёт на бреющем к точке цели
            cur = clamp(cur, -0.35, 0.35) if self.y < GROUND_Y - 120 else cur
        self.vx = math.cos(cur) * spd
        self.vy = math.sin(cur) * spd
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt
        self.smoke_t -= dt
        if self.smoke_t <= 0:
            self.smoke_t = 0.03
            world.particles.append(Particle(self.x, self.y, random.uniform(-14, 14),
                                             random.uniform(-14, 6), 0.9,
                                             (70, 70, 75), 4, smoke=True))
        # столкновение с землёй
        if self.y >= GROUND_Y:
            world.explode(self.x, GROUND_Y, 90 if self.ground_target else 40, self.dmg,
                          self.team, ground=True)
            return False
        # поражение целей
        if self.target:
            r = 26 + max(abs(self.vx), abs(self.vy)) * dt
            if math.hypot(self.target.x - self.x, self.target.y - self.y) < r:
                self.target.hit(self.dmg, world, missile=True)
                world.explode(self.x, self.y, 60, 0, self.team)
                return False
        for p in world.planes:
            if p.alive and p.team != self.team and not self.ground_target:
                if math.hypot(p.x - self.x, p.y - self.y) < 30:
                    p.hit(self.dmg, world, missile=True)
                    world.explode(self.x, self.y, 60, 0, self.team)
                    return False
        return self.life > 0 and -200 < self.x < WORLD_W + 200

    def draw(self, surf, cam):
        sx, sy = self.x - cam[0], self.y - cam[1]
        ang = math.degrees(math.atan2(self.vy, self.vx))
        body = pygame.Surface((self.w + 8, self.h + 4), pygame.SRCALPHA)
        pygame.draw.rect(body, (120, 120, 128), (4, 2, self.w, self.h - 1), border_radius=3)
        pygame.draw.polygon(body, (200, 60, 60), [(self.w + 4, 2), (self.w + 10, 0), (self.w + 10, self.h + 1)])
        flame = (255, 200, 120) if random.random() < 0.7 else (230, 120, 60)
        pygame.draw.polygon(body, flame, [(4, 3), (0, self.h // 2), (4, self.h - 1)])
        r = pygame.transform.rotate(body, -ang)
        surf.blit(r, r.get_rect(center=(sx, sy)))


class Bomb:
    """Сбрасываемая бомба (баллистика)."""
    def __init__(self, x, y, vx, vy, key, spec, team):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.key, self.spec = key, spec
        self.team = team
        self.dmg = spec["dmg"]
        self.cluster = spec.get("cluster", 0)
        self.w, self.h = spec["size"]

    def update(self, dt, world):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 300 * dt          # гравитация
        self.vx *= (1 - 0.06 * dt)   # сопротивление
        if self.y >= GROUND_Y:
            world.explode(self.x, GROUND_Y, 130 if self.dmg > 200 else 90, self.dmg,
                          self.team, ground=True)
            if self.cluster:
                for i in range(self.cluster):
                    bx = self.x + random.uniform(-140, 140)
                    by = GROUND_Y
                    world.explode(bx, by, 45, 35, self.team, ground=True)
            return False
        # попадание по наземной технике напрямую
        for g in world.ground_units():
            if g.alive and g.team != self.team:
                if abs(g.x - self.x) < g.hw + 8 and abs(g.y - self.y) < g.hh + 8:
                    g.hit(self.dmg, world)
                    world.explode(self.x, self.y, 100, 0, self.team, ground=True)
                    return False
        return True

    def draw(self, surf, cam):
        sx, sy = self.x - cam[0], self.y - cam[1]
        ang = math.degrees(math.atan2(self.vy, self.vx))
        body = pygame.Surface((self.w + 10, self.h + 6), pygame.SRCALPHA)
        pygame.draw.ellipse(body, (90, 92, 98), (2, 2, self.w, self.h))
        pygame.draw.rect(body, (60, 60, 66), (0, self.h // 2, 6, 3))
        r = pygame.transform.rotate(body, -ang)
        surf.blit(r, r.get_rect(center=(sx, sy)))


class Flare:
    """Термоловушка — отвлекает ракеты с ГСН."""
    def __init__(self, x, y, team):
        self.x, self.y = x, y
        self.vx = random.uniform(-60, 60); self.vy = random.uniform(-120, -40)
        self.life = 2.6
        self.team = team

    def update(self, dt, world):
        self.x += self.vx * dt; self.y += self.vy * dt
        self.vy += 90 * dt
        self.life -= dt
        if random.random() < 0.5:
            world.particles.append(Particle(self.x, self.y, random.uniform(-30, 30),
                                             random.uniform(-30, 10), 0.5, (255, 210, 140), 3))
        # приманка ракет
        for m in world.missiles:
            if m.target and m.team != self.team and not m.ground_target:
                dm = math.hypot(m.x - self.x, m.y - self.y)
                if dm < 220 and random.random() < 0.35:
                    m.target = None
        return self.life > 0 and self.y < GROUND_Y

    def draw(self, surf, cam):
        sx, sy = self.x - cam[0], self.y - cam[1]
        c = int(200 + 55 * math.sin(self.life * 20))
        pygame.draw.circle(surf, (c, c - 40, 90), (int(sx), int(sy)), 5)


# ======================================================================
# ЧАСТИЦЫ / ЭФФЕКТЫ
# ======================================================================
class Particle:
    def __init__(self, x, y, vx, vy, life, color, size=3, smoke=False):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.life = self.max_life = life
        self.color = color
        self.size = size
        self.smoke = smoke

    def update(self, dt):
        self.x += self.vx * dt; self.y += self.vy * dt
        if self.smoke:
            self.vy -= 8 * dt; self.size += 6 * dt
        else:
            self.vy += 160 * dt
        self.life -= dt
        return self.life > 0

    def draw(self, surf, cam):
        t = self.life / self.max_life
        col = tuple(int(c * t) for c in self.color)
        sx, sy = int(self.x - cam[0]), int(self.y - cam[1])
        if self.smoke:
            s = pygame.Surface((self.size * 2,) * 2, pygame.SRCALPHA)
            pygame.draw.circle(s, col + (int(90 * t),), (self.size, self.size), self.size)
            surf.blit(s, (sx - self.size, sy - self.size))
        else:
            pygame.draw.circle(surf, col, (sx, sy), max(1, int(self.size * t)))


class Explosion:
    def __init__(self, x, y, radius):
        self.x, self.y, self.r, self.max_r = x, y, 6, radius
        self.t = 0.0
        self.dur = 0.35 + radius / 400

    def update(self, dt):
        self.t += dt
        self.r = self.max_r * (self.t / self.dur) ** 0.4
        return self.t < self.dur

    def draw(self, surf, cam):
        k = 1 - self.t / self.dur
        sx, sy = self.x - cam[0], self.y - cam[1]
        col = (int(255 * k), int(190 * k), int(90 * k))
        pygame.draw.circle(surf, col, (int(sx), int(sy)), int(self.r * k) + 1)
        pygame.draw.circle(surf, (int(120 * k),) * 3, (int(sx), int(sy)), int(self.r * k * 0.6) + 1, 2)


# ======================================================================
# САМОЛЁТ — реалистичная 2D-физика
# ======================================================================
class Plane:
    def __init__(self, kind, team, x, y, is_player=False, pilot_name=""):
        self.spec = AIRPLANES[kind]
        self.kind = kind
        self.team = team
        self.is_player = is_player
        self.pilot_name = pilot_name or ("Игрок" if is_player else random.choice(
            ["Соколов", "Громов", "Волков", "Зорин", "Крылов", "Орлов", "Тихий", "Стриж"]))
        self.x, self.y = x, y
        self.vx, self.vy = 0.0, 0.0
        self.heading = 0.0                     # rad, направление носа
        self.pitch_cmd = 0.0                   # команда высоты (-1..1)
        self.throttle = 0.0                    # 0..1
        self.roll = 0.0                        # визуальный крен для поворотов
        self.hp = self.spec["hull"]
        self.max_hp = self.hp
        self.alive = True
        self.on_ground = True
        self.airborne = False
        self.g_loaded = 1.0
        self.stalling = False
        self.flames = 0.0
        self.tail_timer = 0.0
        self.gun_timer = 0.0
        self.drop_timer = 0.0
        self.msl_timer = 0.0
        self.aam_timer = 0.0
        self.flare_timer = 0.0
        self.dead_timer = 0.0
        self.spawn_t = 0.0
        # подвесное вооружение (pylons)
        self.pylon_load = {}
        for slot, ammo_key, count in self.spec["pylons"]:
            default = self.spec["loadout_default"].get(slot, 0)
            self.pylon_load[slot] = [ammo_key] * default
        self.gun_ammo = self.spec["ammo_gun"]
        self.ejected = False
        self.banking = 0.0

    # ------------------- физика -------------------
    def speed(self):
        return math.hypot(self.vx, self.vy)

    def physics(self, dt, world):
        """Подъёмная сила L = q*S*Cl(aoa); тяга вдоль оси; лобовое сопротивление; гравитация.
        Скорости в px/s, массы нормированы; коэффициенты подобраны под игровую шкалу."""
        s = self.spec
        mass_k = s["mass"] / 9000.0            # нормировка массы (су25 ~1.1)
        v = self.speed()
        hx, hy = math.cos(self.heading), math.sin(self.heading)

        # --- тяга двигателя (падает с высотой) ---
        alt_m = max(0.0, (GROUND_Y - self.y) / PX_PER_M)
        rho_f = max(0.45, math.exp(-alt_m / 9000.0))
        twr = s["thrust"] / (s["mass"] * 9.81)              # тяговооружённость реального аналога
        accel = 700.0 * twr * self.throttle * rho_f         # px/s^2 вдоль оси
        ax, ay = hx * accel, hy * accel

        # --- угол атаки и подъёмная сила ---
        vel_ang = math.atan2(self.vy, self.vx) if v > 1 else self.heading
        aoa = angle_diff(self.heading, vel_ang)
        cl = clamp(5.6 * aoa, -1.3, 1.3)       # линейная часть поляры до сваливания
        stall_v = s["vstall"]
        self.stalling = v < stall_v and not self.on_ground
        eff = clamp((v / stall_v) ** 2, 0.0, 1.0)
        lift = 165.0 * mass_k * eff * cl       # на крейсерской aoa~0.1 рад держит вес
        lx, ly = -math.sin(vel_ang) * lift, math.cos(vel_ang) * lift

        # --- лобовое сопротивление ---
        drag_c = s["cd"] * (s["wing"] / 60.0) * 0.0016
        dx_, dy_ = -self.vx * abs(self.vx) * drag_c, -self.vy * abs(self.vy) * drag_c

        # --- гравитация ---
        grav = 165.0 * mass_k * 0.9

        self.vx += (ax + lx + dx_) * dt
        self.vy += (ay + ly + dy_ + grav) * dt

        # --- управление тангажом: скорость поворота зависит от скорости и перегрузки ---
        turn_cap = s["agility"] * clamp(v / s["vcruise"], 0.25, 1.4) * 1.15
        self.heading += self.pitch_cmd * turn_cap * dt
        self.banking += ((self.pitch_cmd * 0.5) - self.banking) * min(1, 6 * dt)

        # перегрузка для HUD
        self.g_loaded = clamp(1 + abs(self.pitch_cmd) * (v / max(1, s["vcruise"])) * 3.2, 0, 9)

        # --- земля ---
        if self.y >= GROUND_Y - 6:
            self.y = GROUND_Y - 6
            # жёсткая посадка: только при заметной вертикальной скорости
            # (на ВПП допустим любой разгон — как у реальных самолётов)
            if self.vy > 260 or (not self.on_ground and abs(self.vx) > 480):
                self.crash(world)
                return
            self.vy = min(self.vy, 0)
            if not self.on_ground:
                if self.speed() > 300:
                    self.crash(world)      # касание на слишком большой скорости
                    return
                world.land_message(self)
            self.on_ground = True
            self.airborne = False
            self.vx *= (1 - 1.6 * dt)          # торможение на ВПП
            self.heading = 0.0 if self.vx >= 0 else math.pi
        else:
            self.on_ground = False
            if not self.airborne and self.speed() > s["vstall"] * 0.9:
                self.airborne = True
                world.takeoff_message(self)

        # границы мира
        self.x = clamp(self.x, 40, WORLD_W - 40)
        self.y = clamp(self.y, 20, GROUND_Y)

        # повреждённый самолёт дымит и горит
        if self.hp < self.max_hp * 0.35 and random.random() < 0.5:
            world.particles.append(Particle(self.x, self.y, self.vx * .3 + random.uniform(-20, 20),
                                            random.uniform(-30, -5), 1.2, (50, 50, 55), 5, smoke=True))
        if self.flames > 0:
            self.flames -= dt
            world.particles.append(Particle(self.x, self.y, random.uniform(-40, 40),
                                            random.uniform(-60, 0), 0.4, (250, 160, 60), 4))

    # ------------------- оружие -------------------
    def nose_point(self):
        hx, hy = math.cos(self.heading), math.sin(self.heading)
        return self.x + hx * 40, self.y + hy * 12

    def fire_cannon(self, world):
        if not self.spec["cannon"] or self.gun_ammo <= 0 or self.on_ground:
            return
        if self.gun_timer > 0:
            return
        spec = AMMO[self.spec["cannon"]]
        self.gun_timer = spec["rof"]
        self.gun_ammo -= 1
        x, y = self.nose_point()
        spread = random.uniform(-0.02, 0.02)
        a = self.heading + spread
        spd = spec["speed"]
        world.bullets.append(Bullet(x, y, math.cos(a) * spd + self.vx, math.sin(a) * spd + self.vy,
                                    spec, self.team))
        world.sound("gun")

    def tail_gunner_fire(self, world, dt):
        """Бортовой стрелок: кормовая турель бьёт по цели позади самолёта."""
        tg = self.spec["tail_gunner"]
        if not tg:
            return
        self.tail_timer -= dt
        if self.tail_timer > 0:
            return
        spec = AMMO[tg]
        rear = self.heading + math.pi
        best = None
        for p in world.planes:
            if p.alive and p.team != self.team:
                d = math.hypot(p.x - self.x, p.y - self.y)
                if d < 900:
                    ang = math.atan2(p.y - self.y, p.x - self.x)
                    if abs(angle_diff(ang, rear)) < 0.75:
                        best = p
                        break
        if best:
            self.tail_timer = spec["rof"]
            x = self.x - math.cos(self.heading) * 38
            y = self.y - math.sin(self.heading) * 10
            a = math.atan2(best.y - y, best.x - x) + random.uniform(-0.05, 0.05)
            world.bullets.append(Bullet(x, y, math.cos(a) * spec["speed"], math.sin(a) * spec["speed"],
                                        spec, self.team))
            world.sound("tailgun")

    def launch_missile(self, world, slot):
        """Пуск с узла подвески. slot: 'aam' | 'rocket' | 'cruise'"""
        load = self.pylon_load.get(slot)
        if not load:
            return False
        timers = {"aam": "aam_timer", "rocket": "msl_timer", "cruise": "msl_timer"}
        tkey = timers.get(slot, "msl_timer")
        if getattr(self, tkey) > 0 or self.on_ground:
            return False
        ammo_key = load.pop(0)
        spec = AMMO[ammo_key]
        setattr(self, tkey, 1.2 if slot == "aam" else 2.0)
        x, y = self.nose_point()
        m = Missile(x, y, self.vx + math.cos(self.heading) * spec["speed"] * 0.4,
                    self.vy + math.sin(self.heading) * spec["speed"] * 0.4,
                    ammo_key, spec, self.team, self)
        world.missiles.append(m)
        world.sound("missile")
        return True

    def drop_bombs(self, world):
        load = self.pylon_load.get("bomb")
        if not load or self.drop_timer > 0:
            return False
        ammo_key = load.pop(0)
        spec = AMMO[ammo_key]
        self.drop_timer = 0.45
        x, y = self.x, self.y + 18
        world.bombs.append(Bomb(x, y, self.vx * 0.9, self.vy + 20, ammo_key, spec, self.team))
        world.sound("drop")
        return True

    def drop_flares(self, world):
        if self.flare_timer > 0:
            return
        self.flare_timer = 3.0
        for _ in range(4):
            world.flare_list.append(Flare(self.x, self.y + 10, self.team))

    # ------------------- урон -------------------
    def hit(self, dmg, world, missile=False):
        armor = self.spec.get("armor", 0)
        dmg *= (1 - armor)
        self.hp -= dmg
        self.flames = max(self.flames, 0.6 if missile else 0.25)
        world.sound("hit")
        if self.hp <= 0 and self.alive:
            if self.is_player:
                world.player_down()
            self.kill(world)

    def kill(self, world):
        self.alive = False
        self.dead_timer = 2.2
        world.explode(self.x, self.y, 70, 0, self.team)
        world.add_kill_log(f"{self.pilot_name} ({self.spec['label']}) сбит")

    def crash(self, world):
        if not self.alive:
            return
        world.explode(self.x, GROUND_Y - 10, 110, 0, self.team, ground=True)
        if self.is_player:
            world.player_down(crashed=True)
        self.kill(world)

    def eject(self, world):
        """Катапультирование пилота (только игрок)."""
        if not self.spec["catapultable"] or self.ejected or not self.alive:
            return False
        self.ejected = True
        self.alive = False
        self.dead_timer = 0.001
        world.explode(self.x, self.y - 20, 30, 0, self.team)
        seat = EjectionSeat(self.x, self.y, self.team, self.pilot_name,
                            self.spec["ejection_seat"], PILOT_LOADOUT.get(self.kind, "AC"))
        world.pilots.append(seat)
        world.add_kill_log(f"{self.pilot_name} катапультировался ({self.spec['ejection_seat']})")
        world.sound("eject")
        return True

    # ------------------- отрисовка -------------------
    def draw(self, surf, assets, cam):
        if not self.alive and self.dead_timer <= 0:
            return
        right, left = assets.plane_variant(self.spec["sprite"], self.spec["scale"])
        facing_right = math.cos(self.heading) >= 0
        img = right if facing_right else left
        tilt = math.degrees(self.heading) * (1 if facing_right else -1) \
               + math.degrees(self.banking) * (1 if facing_right else -1)
        img = pygame.transform.rotozoom(img, tilt if facing_right else -tilt, 1.0) \
            if abs(tilt) > 2 else img
        sx, sy = self.x - cam[0], self.y - cam[1]
        rect = img.get_rect(center=(sx, sy))
        if not self.alive:
            img.set_alpha(180)
        surf.blit(img, rect)
        # подсветка фюзеляжа нуар-бликом
        col = TEAM_COLORS[self.team]
        pygame.draw.line(surf, col, (rect.centerx - 18, rect.centery + rect.height // 2 + 2),
                         (rect.centerx + 18, rect.centery + rect.height // 2 + 2), 2)
        # индикатор направления игрока
        if self.is_player:
            pygame.draw.circle(surf, NOIR_LIGHT, (int(sx), int(sy)), 3, 1)
        # бортовой стрелок — вспышка сзади
        if self.spec["tail_gunner"] and self.tail_timer > 0.12:
            bx = sx - math.cos(self.heading) * 42
            by = sy - math.sin(self.heading) * 12
            pygame.draw.circle(surf, (255, 220, 150), (int(bx), int(by)), 4)


# ======================================================================
# КАТАПУЛЬТА КРЕСЛО -> ПИЛОТ НА ЗЕМЛЕ С ЛИЧНЫМ ОРУЖИЕМ
# ======================================================================
class EjectionSeat:
    def __init__(self, x, y, team, name, seat_type, weapon_key):
        self.x, self.y = x, y - 30
        self.vx = random.uniform(-30, 30)
        self.vy = -420                       # выстрел кресла вверх
        self.team = team
        self.name = name
        self.seat_type = seat_type
        self.weapon_key = weapon_key
        self.parachute = False
        self.landed = False
        self.t = 0
        self.hp = 60
        self.alive = True
        self.fire_timer = 0.0
        self.aim = 0  # направление взгляда: -1 влево, 1 вправо
        self.facing = 1

    def update(self, dt, world):
        self.t += dt
        if not self.landed:
            if self.vy > 60 and not self.parachute and self.t > 0.8:
                self.parachute = True
            drag = 2.4 if self.parachute else 0.15
            self.vy += (200 if not self.parachute else 60) * dt
            self.vy = min(self.vy, 60 if self.parachute else 420)
            self.vx *= (1 - drag * dt)
            self.x += self.vx * dt
            self.y += self.vy * dt
            if self.y >= GROUND_Y - 14:
                self.y = GROUND_Y - 14
                self.landed = True
                world.add_kill_log(f"{self.name}: приземлился с парашютом, достал {PILOT_WEAPONS[self.weapon_key]['name']}")
        else:
            # пеший бой: движение к вражеской наземной технике/пехоте
            self.aim = 0
            tgt = world.nearest_enemy_ground(self.x, self.team, 500)
            if tgt:
                self.facing = 1 if tgt.x > self.x else -1
                self.x += self.facing * 40 * dt
            self.fire_timer -= dt
            if world.time_of_day % 1 < 1:  # всегда днём в игре
                pass
            # стрельба по врагам в пределах видимости
            wspec = PILOT_WEAPONS[self.weapon_key]
            if self.fire_timer <= 0:
                e = world.nearest_enemy_unit(self.x, self.y, self.team, 420)
                if e:
                    self.fire_timer = wspec["rof"]
                    a = math.atan2(e.y - self.y, e.x - self.x) + random.uniform(-0.06, 0.06)
                    spec = dict(kind="gun", dmg=wspec["dmg"], rof=wspec["rof"], life=wspec["life"],
                                size=2, tracer=(240, 230, 190))
                    world.bullets.append(Bullet(self.x + self.facing * 8, self.y - 6,
                                                math.cos(a) * wspec["speed"], math.sin(a) * wspec["speed"],
                                                spec, self.team))
            # по нему тоже стреляют вражеские наземные юниты — учтено в их AI

    def hit(self, dmg, world, missile=False):
        self.hp -= dmg
        if self.hp <= 0 and self.alive:
            self.alive = False
            world.add_kill_log(f"{self.name} погиб на земле")
            world.explode(self.x, self.y, 20, 0, self.team)

    def draw(self, surf, cam):
        sx, sy = int(self.x - cam[0]), int(self.y - cam[1])
        col = TEAM_COLORS[self.team]
        if not self.landed:
            # кресло/человек
            pygame.draw.rect(surf, (70, 70, 78), (sx - 4, sy - 6, 8, 12))
            pygame.draw.circle(surf, NOIR_LIGHT, (sx, sy - 10), 3)
            if self.parachute:
                pygame.draw.arc(surf, NOIR_GRAY, (sx - 22, sy - 46, 44, 26), 0.2, math.pi - 0.2, 2)
                pygame.draw.lines(surf, NOIR_GRAY, False,
                                  [(sx - 18, sy - 26), (sx - 3, sy - 8), (sx + 3, sy - 8), (sx + 18, sy - 26)], 1)
        else:
            # пехота с личным оружием
            pygame.draw.line(surf, col, (sx, sy - 4), (sx, sy + 8), 3)
            pygame.draw.circle(surf, NOIR_LIGHT, (sx, sy - 8), 4)
            gun_len = 10 if self.weapon_key != "AC" else 5
            pygame.draw.line(surf, (140, 140, 150), (sx, sy - 1),
                             (sx + self.facing * gun_len, sy - 2), 2)
