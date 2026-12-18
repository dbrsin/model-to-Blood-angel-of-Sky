# -*- coding: utf-8 -*-
"""Загрузка и подготовка нуар-ассетов из репозитория (model and background).

Модели самолётов берутся из изображений репозитория; при необходимости
(топ-вид) поворачиваются в боковой вид. Если файлов нет — генерируются
силуэтные заглушки, чтобы игра запускалась везде.
"""
import os
import pygame

ASSET_DIR = os.path.join(os.path.dirname(__file__), "assets")

PLANE_KEYS = ["su25", "tu160", "il28", "tu22m3", "tu16", "tu95"]


def _fallback_plane(key):
    """Силуэт самолёта (нос вправо), рисуемый кодом — нуар-стиль."""
    surf = pygame.Surface((240, 70), pygame.SRCALPHA)
    body = pygame.Color("150,155,165")
    dark = pygame.Color("60,62,70")
    # фюзеляж
    pygame.draw.polygon(surf, body, [(10, 40), (60, 30), (200, 26), (238, 35), (200, 46), (60, 50)])
    # крыло
    pygame.draw.polygon(surf, dark, [(90, 36), (150, 36), (120, 66), (85, 66)])
    pygame.draw.polygon(surf, dark, [(95, 34), (150, 34), (170, 6), (130, 8)])
    # хвост
    pygame.draw.polygon(surf, dark, [(14, 38), (34, 38), (26, 8), (12, 10)])
    return surf


class Assets:
    def __init__(self, screen_size=(1280, 720)):
        self.planes = {}      # key -> (right_surf, left_surf)
        self.plane_small = {} # scaled variants for bots
        self.sky = None
        self.airfield = None
        self._load_all(screen_size)

    def _try(self, fname):
        p = os.path.join(ASSET_DIR, fname)
        if os.path.exists(p):
            try:
                return pygame.image.load(p).convert_alpha()
            except Exception:
                return None
        return None

    def _load_all(self, screen_size):
        sw, sh = screen_size
        # --- небо: тайл на всю ширину мира + затемнение к краям
        sky_src = self._try("sky_noir.png") or self._try("sky.png")
        if sky_src:
            self.sky = pygame.transform.smoothscale(sky_src, (sw, int(sh * 0.72)))
        else:
            self.sky = pygame.Surface((sw, int(sh * 0.72)))
            for y in range(self.sky.get_height()):
                t = y / self.sky.get_height()
                c = int(18 + 60 * t)
                pygame.draw.line(self.sky, (c, c, int(c * 1.15)), (0, y), (sw, y))
        # --- аэродром
        air_src = self._try("airfield_noir.png") or self._try("airfield.png")
        if air_src:
            self.airfield = pygame.transform.smoothscale(air_src, (sw, int(sh * 0.30)))
        else:
            self.airfield = pygame.Surface((sw, int(sh * 0.30)))
            self.airfield.fill((20, 20, 24))

        # --- модели самолётов (изображения из репозитория)
        for key in PLANE_KEYS:
            right = self._try(f"plane_{key}.png")
            left = self._try(f"plane_{key}_flip.png")
            if right is None:
                right = _fallback_plane(key)
            if left is None:
                left = pygame.transform.flip(right, True, False)
            self.planes[key] = (right, left)

    def plane_variant(self, key, scale):
        """Масштабированная пара спрайтов (для ботов/разных классов)."""
        ck = (key, round(scale, 2))
        if ck not in self.plane_small:
            r, l = self.planes[key]
            w = max(24, int(r.get_width() * scale))
            h = max(10, int(r.get_height() * scale))
            rr = pygame.transform.smoothscale(r, (w, h))
            ll = pygame.transform.smoothscale(l, (w, h))
            self.plane_small[ck] = (rr, ll)
        return self.plane_small[ck]
