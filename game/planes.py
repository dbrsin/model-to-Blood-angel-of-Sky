# -*- coding: utf-8 -*-
"""Каталог самолётов и подвесного вооружения.

Вооружение соответствует реальным аналогам:
 Су-25  : СППТ-23 (двухствольная 23-мм пушка), БК-СМ кассетные, ФАБ-500, Х-29, Р-60
 ТУ-160 : Х-55/Х-55СМ крылатые ракеты (внутрифюзеляжный барабан + узлы), Х-101
 ТУ-22М3: Х-22 / Х-32, ФАБ-3000, Кинжал (М-17)
 ТУ-16  : ФАБ-3000, ЯБ, КС, Х-20
 ТУ-95  : ФАБ-500/ФАБ-1500, Х-55, Рапира (РКС)
 ИЛ-28  : ФАБ-100/250/500, КД, Х-23? — исторически бомбы + НПБ; добавим АГС-ОНАЛА
Также у каждого есть бортовой стрелок (где он был в реальности):
 Су-25 — нет штатного стрелка, но есть НУС назад? Реально: у ТУ-16/ТУ-95/ТУ-22М3 —
 кормовая турель с 23-мм пушками (АМ-23/Ш-30К), у ИЛ-28 — кормовая турель НПБ-23 (2х23мм).
 У ТУ-160/ИЛ-76 стрелка нет; для игры всем даём оборонительный огонь (для ТУ-160 — "нет").
"""

# Типы боеприпасов
# kind: gun | rocket(AAM) | missile(CRM cruise) | bomb | casette
AMMO = {
    # --- пушки ---
    "SPPT23":   dict(kind="gun",   name="СППТ-23",   dmg=14, rof=0.09, speed=1600, life=0.75,
                     tracer=(230, 220, 180), size=3),
    "AM23_TAIL":dict(kind="gun",   name="АМ-23 (турель)", dmg=12, rof=0.16, speed=1500, life=0.8,
                     tracer=(240, 200, 150), size=3, rear=True),
    "NPB23":    dict(kind="gun",   name="НПБ-23",    dmg=12, rof=0.18, speed=1500, life=0.8,
                     tracer=(240, 200, 150), size=3, rear=True),
    "SH30K":    dict(kind="gun",   name="Ш-30К",     dmg=16, rof=0.22, speed=1550, life=0.85,
                     tracer=(240, 210, 160), size=4, rear=True),
    # --- ракеты воздух-воздух ---
    "R60":      dict(kind="aam",   name="Р-60",      dmg=45, speed=760, life=6.0, seek=3.4,
                     boresight=True, size=(14, 4)),
    "R77":      dict(kind="aam",   name="Р-77",      dmg=70, speed=900, life=9.0, seek=2.6,
                     boresight=False, size=(18, 5)),
    # --- крылатые / большие ракеты ---
    "X55":      dict(kind="cruise",name="Х-55",      dmg=120,speed=300, life=30.0, seek=1.1,
                     ground=True, size=(26, 6)),
    "X101":     dict(kind="cruise",name="Х-101",     dmg=150,speed=320, life=32.0, seek=1.2,
                     ground=True, size=(28, 6)),
    "X22":      dict(kind="cruise",name="Х-22",      dmg=200,speed=520, life=14.0, seek=1.6,
                     ground=True, size=(30, 7)),
    "X29":      dict(kind="missile",name="Х-29",     dmg=90, speed=620, life=8.0, seek=2.2,
                     ground=True, size=(20, 5)),
    "SKH23":    dict(kind="missile",name="С-24",     dmg=55, speed=480, life=6.0, seek=1.4,
                     ground=True, size=(16, 4)),
    # --- бомбы ---
    "FAB500":   dict(kind="bomb",  name="ФАБ-500",   dmg=140, drop_speed=0.0, size=(12, 7)),
    "FAB3000":  dict(kind="bomb",  name="ФАБ-3000",  dmg=320, drop_speed=0.0, size=(18, 9)),
    "RBK":      dict(kind="bomb",  name="РБК-500 ЗАБ", dmg=90, drop_speed=0.0, size=(13, 7), cluster=4),
}

# Пилотское (личное) оружие после катапультирования
PILOT_WEAPONS = {
    "AC":  dict(name="АПС (" + chr(1056) + ") [пистолет]", dmg=9,  rof=0.22, speed=900,  life=0.7),
    "PK":  dict(name="ПКМ (пулемёт)",                    dmg=13, rof=0.12, speed=1100, life=1.1),
    "SAV": dict(name="САВ (автомат)",                    dmg=16, rof=0.14, speed=1000, life=1.0),
}

# ---- Самолёты ----
# mass kg, wing m^2, thrust N, drag Cd*S, cannon, pylons (список узлов подвески),
# tail_gunner (тип или None), crew, hull HP, stall/cruise speeds px/s
AIRPLANES = {
    "su25": dict(
        label="Су-25 «Грач»", sprite="su25", scale=0.62,
        mass=9900, wing=30.1, thrust=2*41800*1.9, cd=0.026,
        hull=220, armor=0.35,                  # бронированная кабина
        cannon="SPPT23", ammo_gun=400,
        pylons=[("bomb", "FAB500", 2), ("rocket", "X29", 2), ("aam", "R60", 2)],
        loadout_default={"bomb": 2, "rocket": 1, "aam": 2},
        tail_gunner=None,                      # у реального Су-25 стрелка нет,
        gunner=None,                           # но есть оборона от атакующего сзади через Р-60
        crew=1, vcruise=300, vmax=460, vstall=150, agility=1.15,
        catapultable=True, ejection_seat="К-36",
    ),
    "il28": dict(
        label="Ил-28", sprite="il28", scale=0.55,
        mass=18400, wing=60.0, thrust=2*2650*14.5, cd=0.031,
        hull=150, armor=0.1,
        cannon=None, ammo_gun=0,
        pylons=[("bomb", "FAB500", 3), ("bomb", "RBK", 1)],
        loadout_default={"bomb": 3},
        tail_gunner="NPB23",                   # кормовая турель НПБ-23 (2х23 мм)
        crew=3, vcruise=260, vmax=350, vstall=120, agility=0.7,
        catapultable=True, ejection_seat="СК-1 (только пилот)",
    ),
    "tu16": dict(
        label="Ту-16", sprite="tu16", scale=0.62,
        mass=52700, wing=165.0, thrust=2*1100*16.0, cd=0.034,
        hull=190, armor=0.05,
        cannon=None, ammo_gun=0,
        pylons=[("bomb", "FAB3000", 1), ("bomb", "FAB500", 3), ("cruise", "X55", 1)],
        loadout_default={"bomb": 3, "cruise": 1},
        tail_gunner="AM23_TAIL",               # кормовая турель ДК-2 (2хАМ-23)
        crew=6, vcruise=240, vmax=310, vstall=110, agility=0.55,
        catapultable=True, ejection_seat="КД-1 (эвакуационные кресла экипажа)",
    ),
    "tu95": dict(
        label="Ту-95МС", sprite="tu95", scale=0.66,
        mass=92000, wing=250.0, thrust=4*14800*2.2, cd=0.036,
        hull=230, armor=0.05,
        cannon=None, ammo_gun=0,
        pylons=[("cruise", "X55", 2), ("bomb", "FAB500", 3)],
        loadout_default={"cruise": 2, "bomb": 2},
        tail_gunner="SH30K",                   # кормовая установка с 23-мм АМ-23/ГШ
        crew=7, vcruise=230, vmax=290, vstall=100, agility=0.45,
        catapultable=True, ejection_seat="К-1 (все члены экипажа)",
    ),
    "tu22m3": dict(
        label="Ту-22М3", sprite="tu22m3", scale=0.66,
        mass=63500, wing=183.0, thrust=2*14160*2.4, cd=0.030,
        hull=210, armor=0.08,
        cannon=None, ammo_gun=0,
        pylons=[("cruise", "X22", 2), ("bomb", "FAB3000", 1), ("bomb", "FAB500", 2)],
        loadout_default={"cruise": 2, "bomb": 1},
        tail_gunner="SH30K",                   # кормовая установка КДБ-68Ц с ГШ-23
        crew=4, vcruise=320, vmax=500, vstall=150, agility=0.6,
        catapultable=True, ejection_seat="Кабина К-36ДМ (катапультирование всех)",
    ),
    "tu160": dict(
        label="Ту-160 «Белый лебедь»", sprite="tu160", scale=0.70,
        mass=137000, wing=360.0, thrust=4*24500*2.6, cd=0.024,
        hull=260, armor=0.05,
        cannon=None, ammo_gun=0,
        pylons=[("cruise", "X101", 2), ("cruise", "X55", 2), ("aam", "R77", 2)],
        loadout_default={"cruise": 3, "aam": 2},
        tail_gunner=None,                      # у Ту-160 стрелка нет (ракеты обороны)
        crew=4, vcruise=340, vmax=560, vstall=160, agility=0.5,
        catapultable=True, ejection_seat="К-36ДМ (всего экипажа)",
    ),
}

# Какие личные weapons получает пилот по типу машины (как в реальности у лётчиков)
PILOT_LOADOUT = {
    "su25": "AC", "il28": "AC", "tu16": "PK", "tu95": "PK",
    "tu22m3": "AC", "tu160": "AC",
}
