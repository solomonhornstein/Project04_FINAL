"""All drawing code: the city map, cars, markers and the minimap.
Everything is drawn with pygame shapes, so there are no image files."""

import math
import random

import pygame
from settings import (TILE, BLOCK, WATER, ROAD, SIDEWALK, BUILDING, PARK, WATER_T,
                      CAR_TYPES, ASPHALT, LANE, CURB, SIDEWALK_C, GRASS, TREE, WATER_C,
                      SIREN_RED, SIREN_BLUE, ACCENT)

ROOF_COLORS = [(150, 112, 92), (120, 128, 140), (168, 160, 140), (96, 104, 120),
               (140, 90, 80), (110, 120, 100), (176, 150, 112), (90, 96, 110)]


def shade(color, f):
    return tuple(max(0, min(255, int(c * f))) for c in color)


# ---------------------------------------------------------------- city map

def build_city_surface(city, seed=1):
    """Render the whole map once. The game blits the visible part each frame."""
    rng = random.Random(seed)
    size = city.pixel_size
    surf = pygame.Surface((size, size))

    for y in range(city.size):
        for x in range(city.size):
            t = city.tiles[y][x]
            r = pygame.Rect(x * TILE, y * TILE, TILE, TILE)
            if t == ROAD or t == BUILDING:          # buildings get a roof drawn later
                pygame.draw.rect(surf, ASPHALT, r)
                for _ in range(6):
                    surf.set_at((r.x + rng.randrange(TILE), r.y + rng.randrange(TILE)),
                                shade(ASPHALT, rng.choice((0.85, 1.15))))
            elif t == SIDEWALK:
                pygame.draw.rect(surf, SIDEWALK_C, r)
                pygame.draw.rect(surf, shade(SIDEWALK_C, 0.88), r, 1)
            elif t == PARK:
                pygame.draw.rect(surf, GRASS, r)
                for _ in range(10):
                    surf.set_at((r.x + rng.randrange(TILE), r.y + rng.randrange(TILE)),
                                shade(GRASS, rng.choice((0.8, 1.2))))
            elif t == WATER_T:
                pygame.draw.rect(surf, WATER_C, r)
                if rng.random() < 0.35:
                    wx, wy = r.x + rng.randrange(4, 20), r.y + rng.randrange(6, 26)
                    pygame.draw.arc(surf, shade(WATER_C, 1.35), (wx, wy, 10, 5), 0.3, 2.8, 1)

    # curbs where sidewalk meets road
    for y in range(city.size):
        for x in range(city.size):
            if city.tiles[y][x] != SIDEWALK:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if city.tile((x + dx, y + dy)) == ROAD:
                    if dx:
                        cx = x * TILE + (TILE - 2 if dx > 0 else 0)
                        pygame.draw.rect(surf, CURB, (cx, y * TILE, 2, TILE))
                    else:
                        cy = y * TILE + (TILE - 2 if dy > 0 else 0)
                        pygame.draw.rect(surf, CURB, (x * TILE, cy, TILE, 2))

    _draw_lane_markings(city, surf)

    # park trees and paths
    for x0, y0 in city.parks:
        area = pygame.Rect((x0 + 1) * TILE, (y0 + 1) * TILE, 4 * TILE, 4 * TILE)
        pygame.draw.line(surf, (150, 140, 110), area.midleft, area.midright, 6)
        pygame.draw.line(surf, (150, 140, 110), area.midtop, area.midbottom, 6)
        for _ in range(7):
            tx = area.x + rng.randrange(14, area.w - 14)
            ty = area.y + rng.randrange(14, area.h - 14)
            if abs(tx - area.centerx) < 10 or abs(ty - area.centery) < 10:
                continue
            rad = rng.randrange(9, 14)
            pygame.draw.circle(surf, (20, 50, 25), (tx + 4, ty + 4), rad)     # shadow
            pygame.draw.circle(surf, TREE, (tx, ty), rad)
            pygame.draw.circle(surf, shade(TREE, 1.35), (tx - 3, ty - 3), rad // 2)

    # building shadows, then roofs
    # (No transparent layers anywhere: they draw incorrectly on some Macs.
    #  Shadows darken the ground with a multiply blend instead.)
    for bx, by, bw, bh in city.building_rects:
        surf.fill((150, 150, 150), (bx * TILE + 8, by * TILE + 8, bw * TILE, bh * TILE),
                  special_flags=pygame.BLEND_RGB_MULT)
    for rect in city.building_rects:
        _draw_building(surf, rect, rng)
    return surf.convert()


def _draw_lane_markings(city, surf):
    """Dashed center lines down the middle of each 2-tile road band."""
    for y in range(city.size):
        for x in range(city.size):
            if city.tiles[y][x] != ROAD:
                continue
            ox, oy = (x - WATER) % BLOCK, (y - WATER) % BLOCK
            in_h_band, in_v_band = oy < 2, ox < 2
            if in_h_band and not in_v_band and oy == 0:          # horizontal road
                ly = (y + 1) * TILE - 1
                pygame.draw.line(surf, LANE, (x * TILE + 4, ly), (x * TILE + 18, ly), 2)
            if in_v_band and not in_h_band and ox == 0:          # vertical road
                lx = (x + 1) * TILE - 1
                pygame.draw.line(surf, LANE, (lx, y * TILE + 4), (lx, y * TILE + 18), 2)


def _draw_building(surf, rect, rng):
    bx, by, bw, bh = rect
    r = pygame.Rect(bx * TILE, by * TILE, bw * TILE, bh * TILE)
    base = rng.choice(ROOF_COLORS)
    pygame.draw.rect(surf, shade(base, 0.6), r)                      # walls seen at the edge
    roof = r.inflate(-6, -6)
    pygame.draw.rect(surf, base, roof)
    pygame.draw.rect(surf, shade(base, 1.18), roof, 2)               # roof parapet
    pygame.draw.line(surf, shade(base, 1.35), roof.topleft, roof.topright, 2)
    # rooftop clutter: AC units, vents, a water tank or a helipad
    for _ in range(rng.randrange(1, 4)):
        w, h = rng.randrange(8, 16), rng.randrange(8, 14)
        x = rng.randrange(roof.x + 4, roof.right - w - 4)
        y = rng.randrange(roof.y + 4, roof.bottom - h - 4)
        pygame.draw.rect(surf, shade(base, 0.7), (x + 2, y + 2, w, h))
        pygame.draw.rect(surf, shade(base, 1.25), (x, y, w, h))
        pygame.draw.rect(surf, shade(base, 0.8), (x, y, w, h), 1)
    if rng.random() < 0.3:
        cx = rng.randrange(roof.x + 12, roof.right - 12)
        cy = rng.randrange(roof.y + 12, roof.bottom - 12)
        pygame.draw.circle(surf, shade(base, 0.65), (cx + 2, cy + 2), 7)
        pygame.draw.circle(surf, (120, 92, 70), (cx, cy), 7)
        pygame.draw.circle(surf, (90, 68, 52), (cx, cy), 7, 1)
    if bw >= 4 and bh >= 4 and rng.random() < 0.25:
        pygame.draw.circle(surf, shade(base, 0.8), roof.center, 20, 3)
        font = pygame.font.SysFont("arial", 22, bold=True)
        h = font.render("H", True, shade(base, 0.8))
        surf.blit(h, h.get_rect(center=roof.center))


# ---------------------------------------------------------------- cars

_sprite_cache = {}
KEY = (255, 0, 255)


def car_sprite(kind):
    """A car facing right (angle 0). Rotated when drawn."""
    if kind in _sprite_cache:
        return _sprite_cache[kind]
    st = CAR_TYPES[kind]
    L, W = st["length"], st["width"]
    s = pygame.Surface((L + 4, W + 4))
    s.fill(KEY)
    s.set_colorkey(KEY)          # magenta = see-through (works on every Mac)
    body = pygame.Rect(2, 2, L, W)
    color = st["color"]
    pygame.draw.rect(s, shade(color, 0.55), body, border_radius=5)
    pygame.draw.rect(s, color, body.inflate(-2, -2), border_radius=5)
    if kind == "police":     # white doors band
        pygame.draw.rect(s, (235, 235, 235), (body.x + L * 0.3, body.y + 1, L * 0.35, W - 2))
    if kind == "sports":     # racing stripes
        for dy in (-3, 2):
            pygame.draw.rect(s, (245, 245, 245), (body.x + 2, body.centery + dy, L - 4, 2))
    # windows: windshield toward the front (right), rear window at the back
    glass = (40, 52, 70)
    pygame.draw.rect(s, glass, (body.right - L * 0.36, body.y + 3, L * 0.13, W - 6), border_radius=2)
    pygame.draw.rect(s, glass, (body.x + L * 0.14, body.y + 3, L * 0.1, W - 6), border_radius=2)
    pygame.draw.rect(s, shade(color, 1.12), (body.x + L * 0.25, body.y + 3, L * 0.37, W - 6), border_radius=2)
    if kind == "van":
        pygame.draw.rect(s, shade(color, 0.92), (body.x + 3, body.y + 3, L * 0.55, W - 6))
    # headlights / taillights
    pygame.draw.rect(s, (255, 250, 200), (body.right - 3, body.y + 2, 2, 4))
    pygame.draw.rect(s, (255, 250, 200), (body.right - 3, body.bottom - 6, 2, 4))
    pygame.draw.rect(s, (200, 30, 30), (body.x + 1, body.y + 2, 2, 4))
    pygame.draw.rect(s, (200, 30, 30), (body.x + 1, body.bottom - 6, 2, 4))
    if kind == "beater":     # dents and a mismatched door
        pygame.draw.circle(s, shade(color, 0.7), (body.x + L * 0.7, body.y + 5), 3)
        pygame.draw.circle(s, shade(color, 0.75), (body.x + L * 0.35, body.bottom - 5), 2)
        pygame.draw.rect(s, (90, 110, 95), (body.x + L * 0.42, body.bottom - 4, L * 0.22, 3))
    if kind == "taxi":
        pygame.draw.rect(s, (30, 30, 30), (body.centerx - 3, body.centery - 4, 6, 8))
    _sprite_cache[kind] = s
    return s


def draw_car(surface, car, offset, t=0.0, siren=False, highlight=False):
    pos = car.pos - offset
    deg = -math.degrees(car.angle)
    sprite = car_sprite(car.kind)
    if siren:
        sprite = sprite.copy()
        flip = int(t * 8) % 2
        cx, cy = sprite.get_width() // 2 + 2, sprite.get_height() // 2
        pygame.draw.rect(sprite, SIREN_RED if flip else (90, 20, 20), (cx - 2, cy - 7, 4, 7))
        pygame.draw.rect(sprite, (20, 30, 90) if flip else SIREN_BLUE, (cx - 2, cy, 4, 7))
    # shadow: the car's outline, offset, darkening whatever is under it
    sh = _shadow_sprite(car.kind)
    sh = pygame.transform.rotate(sh, deg)
    surface.blit(sh, sh.get_rect(center=(pos.x + 4, pos.y + 5)), special_flags=pygame.BLEND_RGB_MULT)
    if highlight:
        pygame.draw.circle(surface, (255, 255, 255), pos, car.length / 2 + 6, 1)
    rotated = pygame.transform.rotate(sprite, deg)
    surface.blit(rotated, rotated.get_rect(center=pos))
    if siren:   # flashing glow on the ground (additive light, no alpha)
        glow = _glow(34, SIREN_RED if int(t * 8) % 2 else SIREN_BLUE, 0.22)
        surface.blit(glow, glow.get_rect(center=pos), special_flags=pygame.BLEND_RGB_ADD)


def skid_dot():
    """Blit with BLEND_RGB_MULT: white leaves the road alone, gray darkens it."""
    s = pygame.Surface((5, 5))
    s.fill((255, 255, 255))
    pygame.draw.circle(s, (185, 185, 190), (2, 2), 2)
    return s


_shadow_cache, _glow_cache = {}, {}


def _shadow_sprite(kind):
    """White box with a gray car-shaped patch, for a multiply-blend shadow."""
    if kind not in _shadow_cache:
        st = CAR_TYPES[kind]
        s = pygame.Surface((st["length"] + 8, st["width"] + 8))
        s.fill((255, 255, 255))
        pygame.draw.rect(s, (150, 150, 150), (2, 2, st["length"] + 4, st["width"] + 4), border_radius=7)
        _shadow_cache[kind] = s
    return _shadow_cache[kind]


def _glow(radius, color, strength):
    """Black square with a soft colored disc, for an additive-blend glow."""
    key = (radius, color, strength)
    if key not in _glow_cache:
        s = pygame.Surface((radius * 2, radius * 2))
        s.fill((0, 0, 0))
        for r in range(radius, 0, -2):
            k = strength * (1 - r / radius) ** 0.7
            pygame.draw.circle(s, shade(color, k), (radius, radius), r)
        _glow_cache[key] = s
    return _glow_cache[key]


# ---------------------------------------------------------------- markers

def draw_payphone(surface, pos, t, ringing):
    r = pygame.Rect(0, 0, 12, 16)
    r.center = pos
    pygame.draw.rect(surface, (30, 60, 110), r, border_radius=2)
    pygame.draw.rect(surface, (150, 200, 255), r.inflate(-6, -8), border_radius=1)
    if ringing:
        k = (t * 1.6) % 1
        col = (120, 220, 255)
        pygame.draw.circle(surface, col, pos, 12 + 26 * k, 2)
        pygame.draw.circle(surface, col, pos, 12 + 26 * ((k + 0.5) % 1), 1)


def draw_target(surface, pos, t):
    pulse = 18 + 4 * math.sin(t * 6)
    glow = _glow(32, ACCENT, 0.35)
    surface.blit(glow, glow.get_rect(center=pos), special_flags=pygame.BLEND_RGB_ADD)
    pygame.draw.circle(surface, ACCENT, pos, pulse, 3)
    pygame.draw.circle(surface, ACCENT, pos, 4)


def draw_arrow(surface, origin, direction, color, dist=48):
    if direction.length_squared() == 0:
        return
    d = direction.normalize()
    tip = origin + d * (dist + 10)
    left = origin + d * dist + d.rotate(90) * 7
    right = origin + d * dist + d.rotate(-90) * 7
    pygame.draw.polygon(surface, (0, 0, 0), [tip + (1, 2), left + (1, 2), right + (1, 2)])
    pygame.draw.polygon(surface, color, [tip, left, right])


# ---------------------------------------------------------------- minimap

MINI = 3   # pixels per tile


def build_minimap(city):
    colors = {ROAD: (95, 95, 102), SIDEWALK: (70, 70, 74), BUILDING: (38, 38, 44),
              PARK: (50, 100, 50), WATER_T: (25, 50, 90)}
    s = pygame.Surface((city.size * MINI, city.size * MINI))
    for y in range(city.size):
        for x in range(city.size):
            s.fill(colors[city.tiles[y][x]], (x * MINI, y * MINI, MINI, MINI))
    return s.convert()


def draw_chop_shop(surface, pos, t, open_for_business, font):
    """A garage with a roll-up door, a CHOP SHOP sign and a painted pad to park on."""
    x, y = int(pos[0]), int(pos[1])
    col = (90, 235, 130) if open_for_business else (255, 70, 70)
    pulse = 0.7 + 0.3 * math.sin(t * 4)
    # parking pad: where you stop to sell (dashed ring)
    for k in range(16):
        a0, a1 = k * math.pi / 8, k * math.pi / 8 + math.pi / 14
        pygame.draw.arc(surface, shade(col, 0.55 + 0.25 * pulse), (x - 36, y - 36, 72, 72), a0, a1, 3)
    # garage
    r = pygame.Rect(0, 0, 46, 34)
    r.midbottom = (x, y - 8)
    pygame.draw.rect(surface, (18, 18, 22), r.move(4, 4), border_radius=4)          # shadow
    pygame.draw.rect(surface, (62, 64, 74), r, border_radius=4)                     # walls
    pygame.draw.rect(surface, (96, 98, 112), r, 2, border_radius=4)
    door = pygame.Rect(r.x + 7, r.y + 9, r.w - 14, r.h - 9)
    pygame.draw.rect(surface, (128, 132, 146), door)
    for yy in range(door.y + 3, door.bottom, 4):                                   # door slats
        pygame.draw.line(surface, (92, 96, 108), (door.x, yy), (door.right - 1, yy))
    # sign
    label = font.render("CHOP SHOP $", True, shade(col, pulse))
    sign = label.get_rect().inflate(12, 6)
    sign.midbottom = (x, r.top - 3)
    pygame.draw.rect(surface, (12, 12, 16), sign.move(2, 2), border_radius=4)
    pygame.draw.rect(surface, (20, 20, 26), sign, border_radius=4)
    pygame.draw.rect(surface, shade(col, pulse), sign, 1, border_radius=4)
    surface.blit(label, label.get_rect(center=sign.center))
