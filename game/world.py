# -*- coding: utf-8 -*-
"""Мир игры: физический шаг, столкновения, ИИ ботов, режимы, условия победы."""
import math
import random
import pygame

from config import (WORLD_W, WORLD_H, GROUND_Y, PX_PER_M, MAX_SPEED_FACTOR,
                   AAA_RANGE, AAA_ROF, SAM_RANGE, SAM_ROF, FRONT_TIME_LIMIT,
                   ARTILLERY_COUNT, TEAM_COLORS, NOIR_GRAY)
from entities import (Plane, Bullet, Missile, Bomb, Flare, Particle, Explosion,
                      EjectionSeat, clamp, angle_diff)
from ground import AAA, SAM, Artillery, Tank, Infantry, Shell, TEAM_NAME
from planes import AIRPLANES

DOGFIGHT_KINDS = ["su25", "su25", "il28"]
BOMBER_KINDS = ["tu160", "tu22m3", "tu95", "tu16"]


class World:
    def __init__(self, mode="dm2", player_kind="su25"):
        self.mode = mode            # 'dm2' | 'front'
        self.time = 0.0
        self.time_of_day = 0.0
        self.planes = []
        self.bullets = []
        self.missiles = []
        self.bombs = []
        self.flare_list = []
        self.particles = []
        self.explosions = []
        self.pilots = []             # катапультировавшиеся пилоты с личным оружием
        self.ground = []             # ПВО/артиллерия/танки/пехота
        self.shells = []
        self.log = []
        self.game_over = None        # None | строка результата
        self.score = {0: 0, 1: 0}
        self.respawn = {}            # id(plane)->timer for bots
        self.player = None
        self.player_dead_timer = 0.0
        self.aaa_range, self.aaa_rof = AAA_RANGE, AAA_ROF
        self.sam_range, self.sam_rof = SAM_RANGE, SAM_ROF
        self.front_time = FRONT_TIME_LIMIT
        self.art_destroyed = {0: 0, 1: 0}
        self.landed = False          # десант нападающих высажен
        self.land_timer = 45.0       # сек до высадки после уничтожения артиллерии
        self.capture = 0.0           # прогресс захвата аэродрома обороняющихся
        self.attacker_team = 1       # красные нападают
        self.defender_team = 0       # синие обороняются (аэродром игрока)
        self._setup(player_kind)

    # ------------------------------------------------------------------
    def airfield_x(self, team):
        return 700 if team == 0 else WORLD_W - 700

    def _add_airfield_defenses(self, team):
        ax = self.airfield_x(team)
        self.ground.append(AAA(ax - 160, team))
        self.ground.append(AAA(ax + 160, team))
        self.ground.append(SAM(ax + (260 if team == 0 else -260), team))

    def _setup(self, player_kind):
        if self.mode == "dm2":
            self._add_airfield_defenses(0)
            self._add_airfield_defenses(1)
            self.player = Plane(player_kind, 0, 620, GROUND_Y - 6, is_player=True)
            self.planes.append(self.player)
            # ведомый-бот стартует позади игрока (реальный порядок на ВПП)
            wing = Plane(DOGFIGHT_KINDS[1], 0, 380, GROUND_Y - 6)
            self.planes.append(wing)
            for i in range(2):
                e = Plane(random.choice(DOGFIGHT_KINDS), 1, WORLD_W - 640 - i * 220, GROUND_Y - 6)
                self.planes.append(e)
        else:  # линия фронта
            self._add_airfield_defenses(0)
            self._add_airfield_defenses(1)
            # артиллерия обороняющихся (цель для нападающих) — у их аэродрома
            dx = self.airfield_x(self.defender_team)
            for i in range(ARTILLERY_COUNT):
                self.ground.append(Artillery(dx - 320 - i * 220, self.defender_team))
            self.player = Plane(player_kind, self.defender_team, dx - 60, GROUND_Y - 6, is_player=True)
            self.planes.append(self.player)
            # союзные истребители обороняющихся — за игроком, плотнее к краю ВПП
            for i in range(2):
                self.planes.append(Plane("su25", 0, dx - 320 - i * 220, GROUND_Y - 6))
            # вражеские бомбардировщики + истребители прикрытия
            self.spawn_wave_bombers()
            for i in range(2):
                self.planes.append(Plane("su25", 1, WORLD_W - 700 - i * 220, GROUND_Y - 6))
        for p in self.planes:
            p.throttle = 0.0

    def _safe_spawn(self, kind, team, x, **kw):
        """Спавн борта на ВПП: не ставим самолёты друг в друга
        (иначе стартовые столкновения убивают весь строй на взлёте)."""
        occupied = [q.x for q in self.planes if q.alive and abs(q.y - (GROUND_Y - 6)) < 40]
        while any(abs(x - ox) < 170 for ox in occupied):
            x += 190 if team == 0 else -190
        pl = Plane(kind, team, clamp(x, 60, WORLD_W - 60), GROUND_Y - 6, **kw)
        self.planes.append(pl)
        return pl

    def spawn_wave_bombers(self):
        ex = self.airfield_x(self.attacker_team)
        for i in range(2):
            self._safe_spawn(random.choice(BOMBER_KINDS), self.attacker_team,
                             ex - 260 - i * 220)

    # ------------------------------------------------------------------
    def add_kill_log(self, text):
        self.log.append((self.time, text))
        if len(self.log) > 6:
            self.log.pop(0)

    def sound(self, kind):
        pass  # аудио-хуки (в нуар-версии тишина/скристы добавляются в main)

    def explode(self, x, y, radius, dmg, team, ground=False):
        self.explosions.append(Explosion(x, y, radius))
        for _ in range(int(radius / 6)):
            self.particles.append(Particle(x, y, random.uniform(-160, 160),
                                           random.uniform(-220, 40), random.uniform(0.3, 0.9),
                                           (250, 200, 110), random.randint(2, 5)))
        if dmg > 0:
            # урожа наземным целям противника в радиусе
            for g in self.ground_units():
                if g.alive and g.team != team:
                    d = math.hypot(g.x - x, g.y - y)
                    if d < radius + 30:
                        g.hit(dmg * (1 - d / (radius + 60)), self)
            for p in self.planes:
                if p.alive and p.team != team and not p.on_ground:
                    d = math.hypot(p.x - x, p.y - y)
                    if d < radius + 20:
                        p.hit(dmg * 0.4, self)

    def ground_units(self):
        return self.ground

    def nearest_enemy_ground(self, x, team, rng):
        best, bd = None, rng
        for g in self.ground_units():
            if g.alive and g.team != team:
                d = abs(g.x - x)
                if d < bd:
                    best, bd = g, d
        return best

    def nearest_enemy_unit(self, x, y, team, rng):
        best, bd = None, rng
        for g in self.ground_units():
            if g.alive and g.team != team:
                d = math.hypot(g.x - x, g.y - y)
                if d < bd:
                    best, bd = g, d
        for pl in self.pilots:
            if pl.alive and pl.team != team:
                d = math.hypot(pl.x - x, pl.y - y)
                if d < bd:
                    best, bd = pl, d
        return best

    # ------------------------------------------------------------------
    def takeoff_message(self, plane):
        if plane.is_player:
            self.add_kill_log(f"{plane.pilot_name}: отрыв, шасси убраны")

    def land_message(self, plane):
        if plane.is_player:
            self.add_kill_log(f"{plane.pilot_name}: посадка на ВПП")

    def player_down(self, crashed=False):
        self.player_dead_timer = 5.0
        if self.mode == "front" and self.player and self.player.team == self.defender_team:
            pass
        self.add_kill_log("Ваш самолёт потерян" + (" (крушение)" if crashed else ""))

    # ==================================================================
    # ИИ БОТОВ
    # ==================================================================
    def bot_ai(self, p, dt):
        s = p.spec
        enemies = [q for q in self.planes if q.alive and q.team != p.team]
        pri_bomber = p.kind in BOMBER_KINDS
        tgt_alt = GROUND_Y - 900

        if pri_bomber:
            # бомбардировщик: к аэродрому/наземке противника, держит высоту
            goal_x = self.airfield_x(1 - p.team) if self.mode == "front" else \
                     (WORLD_W - 700 if p.team == 0 else 700)
            # цель наземная: артиллерия/ПВО ближе всего
            tg = self.nearest_enemy_ground(p.x, p.team, 1e9)
            gx = tg.x if tg else goal_x
            # ведение цели: сброс/пуск чуть впереди цели по курсу
            lead = clamp(p.speed() * 2.2, 0, 500)
            dirx = 1 if gx > p.x else -1
            aim_x = gx - dirx * (lead if abs(p.x - gx) < 900 else 0)
            cruise_alt = GROUND_Y - (700 if self.mode == "front" else 500)
            if abs(p.x - gx) > 1200:
                err = math.atan2(cruise_alt - p.y, gx - p.x)   # идём к цели на крейсерской
            else:
                err = math.atan2((GROUND_Y - 260) - p.y, aim_x - p.x)  # заход на цель
            self.steer(p, err, throttle=0.85)
            # сброс по наземке рядом
            if tg and abs(p.x - tg.x) < 380 and abs(p.y - tg.y) < 520:
                p.drop_bombs(self)
                if random.random() < 0.5:
                    p.launch_missile(self, "cruise")
            # оборона ракетами воздух-воздух по ближайшему истребителю
            for q in enemies:
                if not pri_bomber and math.hypot(q.x - p.x, q.y - p.y) < 1300:
                    if p.pylon_load.get("aam"):
                        p.launch_missile(self, "aam")
                        p.drop_flares(self)
                    break
        else:
            # истребитель: поиск врага, заход, очередь из пушки, ракеты
            tgt = None
            bd = 1e18
            for q in enemies:
                if q.on_ground:
                    continue
                d = math.hypot(q.x - p.x, q.y - p.y)
                if d < bd:
                    tgt, bd = q, d
            if tgt is None:
                patrol_x = self.airfield_x(p.team) + math.cos(self.time * 0.3 + p.y) * 900
                err = math.atan2(tgt_alt - p.y, patrol_x - p.x)
                self.steer(p, err, throttle=0.7)
            else:
                tx = tgt.x + tgt.vx * 0.5
                ty = tgt.y + tgt.vy * 0.5
                ang = math.atan2(ty - p.y, tx - p.x)
                d = math.hypot(tx - p.x, ty - p.y)
                # не пикировать слишком низко
                if p.y > GROUND_Y - 250 and ang > 0:
                    ang *= 0.4
                self.steer(p, ang, throttle=0.95)
                aim_err = abs(angle_diff(ang, p.heading))
                if d < 650 and aim_err < 0.18:
                    p.fire_cannon(self)
                elif d < 1400 and aim_err < 0.35 and p.pylon_load.get("aam") \
                        and random.random() < 0.02:
                    p.launch_missile(self, "aam")
                if random.random() < 0.004:
                    p.drop_flares(self)
        # уход от ракет
        for m in self.missiles:
            if m.team != p.team and m.target is p:
                if random.random() < 0.05:
                    p.drop_flares(self)
                brg = math.atan2(m.y - p.y, m.x - p.x)
                self.steer(p, brg + math.pi / 2 * random.choice((-1, 1)), throttle=1.0)
                break

    def steer(self, p, want_ang, throttle=0.8):
        err = angle_diff(want_ang, p.heading)
        p.pitch_cmd = clamp(err * 2.4, -1, 1)
        p.throttle += (throttle - p.throttle) * 0.05

    # ==================================================================
    # ШАГ МИРА
    # ==================================================================
    def update(self, dt):
        self.time += dt
        self.time_of_day += dt

        # ---- игрок: управление задаётся в main через input_state ----
        for p in self.planes:
            if p.alive:
                p.gun_timer -= dt; p.drop_timer -= dt; p.msl_timer -= dt
                p.aam_timer -= dt; p.flare_timer -= dt
                p.physics(dt, self)
                p.tail_gunner_fire(self, dt)     # бортовой стрелок работает всегда
            else:
                p.dead_timer -= dt

        # ---- ИИ ботов ----
        for p in self.planes:
            if p.alive and not p.is_player:
                self.bot_ai(p, dt)

        # ---- боеприпасы ----
        self.bullets = [b for b in self.bullets if b.update(dt, self)]
        self.missiles = [m for m in self.missiles if m.update(dt, self)]
        self.bombs = [b for b in self.bombs if b.update(dt, self)]
        self.flare_list = [f for f in self.flare_list if f.update(dt, self)]
        self.shells = [s for s in self.shells if s.update(dt, self)]

        # ---- попадание пуль по самолётам/наземке ----
        for b in self.bullets:
            for p in self.planes:
                if p.alive and p.team != b.team:
                    r = 34 if not p.on_ground else 26
                    if abs(p.x - b.x) < r and abs(p.y - b.y) < r * 0.7:
                        p.hit(b.dmg, self)
                        b.life = -1
                        self.particles.append(Particle(b.x, b.y, 0, 0, 0.2, (255, 220, 150), 4))
            if b.life > 0:
                for g in self.ground_units():
                    if g.alive and g.team != b.team:
                        if abs(g.x - b.x) < g.hw + 6 and abs(g.y - b.y) < g.hh + 10:
                            g.hit(b.dmg, self)
                            b.life = -1
                for pl in self.pilots:
                    if pl.alive and pl.team != b.team:
                        if abs(pl.x - b.x) < 10 and abs(pl.y - b.y) < 16:
                            pl.hit(b.dmg, self)
                            b.life = -1
        self.bullets = [b for b in self.bullets if b.life > 0]

        # ---- наземка ----
        for g in self.ground:
            if g.alive:
                g.update(dt, self)
        self.ground = [g for g in self.ground if g.alive or isinstance(g, Artillery)]

        # ---- пилоты на земле ----
        for pl in self.pilots:
            if pl.alive:
                pl.update(dt, self)

        # ---- частицы/взрывы ----
        self.particles = [pt for pt in self.particles if pt.update(dt)]
        self.explosions = [e for e in self.explosions if e.update(dt)]

        # ---- респавн ботов ----
        alive_counts = {0: 0, 1: 0}
        for p in self.planes:
            if p.alive and not p.is_player:
                alive_counts[p.team] += 1
        for team in (0, 1):
            need = self.bot_quota(team) - alive_counts[team]
            if need > 0 and random.random() < dt * 0.35:
                kinds = DOGFIGHT_KINDS if self.mode == "dm2" else \
                        (BOMBER_KINDS if team == self.attacker_team else DOGFIGHT_KINDS)
                ax = self.airfield_x(team)
                # безопасный спавн на ВПП — без стартовых столкновений
                self._safe_spawn(random.choice(kinds), team,
                                 ax + (-80 if team == 1 else 80))
        self.planes = [p for p in self.planes if p.alive or p.dead_timer > 0]

        # ---- игрок погиб: респавн ----
        if self.player is not None and not self.player.alive and not self.player.ejected:
            self.player_dead_timer -= dt
            if self.player_dead_timer <= 0 and self.game_over is None:
                self.respawn_player()

        # ---- условия режима "Линия фронта" ----
        if self.mode == "front":
            self.update_front(dt)

    def bot_quota(self, team):
        if self.mode == "dm2":
            return 1 if team == 0 else 2      # режим 2 на 2 (игрок+бот vs 2 бота)
        if team == self.attacker_team:
            return 3
        return 2

    def respawn_player(self):
        team = self.player.team if self.player else 0
        kind = self.player.kind if self.player else "su25"
        ax = self.airfield_x(team)
        # спавн в стороне от занятой части ВПП, чтобы не таранить ботов
        self.player = self._safe_spawn(kind, team, ax + (140 if team == 0 else -140),
                                       is_player=True)
        self.add_kill_log("Новый борт на ВПП — взлёт разрешён")

    # ---------------- фронт ----------------
    def artillery_destroyed(self, team):
        if team == self.defender_team:
            n = sum(1 for g in self.ground if isinstance(g, Artillery) and not g.alive)
            self.art_destroyed[team] = n
            if n >= 2 and not self.landed:
                self.landed = True
                self.add_kill_log("Десант нападающих пошёл на высадку! Танки и пехота на берег.")
                self.spawn_landing_force()

    def spawn_landing_force(self):
        ex = self.airfield_x(self.attacker_team)
        for i in range(3):
            self.ground.append(Tank(ex - 400 - i * 120, self.attacker_team, advancing=True))
        for i in range(6):
            self.ground.append(Infantry(ex - 350 - i * 60, self.attacker_team, advancing=True))

    def front_capture_progress(self, team):
        if team == self.attacker_team and self.landed:
            self.capture += 0.08

    def update_front(self, dt):
        if self.game_over:
            return
        self.front_time -= dt
        defenders_alive_art = sum(1 for g in self.ground
                                  if isinstance(g, Artillery) and g.alive)
        destroyed = ARTILLERY_COUNT - defenders_alive_art
        if self.capture >= 1.0:
            self.game_over = ("ПОБЕДА НАПАДАЮЩИХ: аэродром обороняющихся захвачен!", 1)
        elif self.front_time <= 0:
            if destroyed >= 2 and self.landed:
                self.game_over = ("ОБОРОНЯЮЩИЕСЯ УДЕРЖАЛИ АЭРОДРОМ — их победа", 0)
            else:
                self.game_over = ("Время вышло. Артиллерия не подавлена — победа обороняющихся", 0)
        elif destroyed < 2 and self.front_time <= 0:
            self.game_over = ("Нападающие не уничтожили и 2 батарей — победа обороняющихся", 0)
