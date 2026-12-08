"""On-screen interface: fonts, text style, panels and the speedometer.

Everything is drawn with solid colors (no transparent surfaces), because
transparency draws incorrectly on some Macs.
"""

import math

import pygame
import pygame.gfxdraw
from settings import (SCREEN_W, SCREEN_H, WANTED_MAX, BUST_TIME, TEXT, TEXT_DIM, CASH,
                      ACCENT, SIREN_RED, SIREN_BLUE)

# Font choices, best first. Mac fonts lead; the rest are fallbacks.
UI_FONTS = "avenirnextcondensed,avenirnext,helveticaneue,segoeui,liberationsansnarrow,dejavusanscondensed,arial"
DISPLAY_FONTS = "futura,avenirnextcondensed,impact,liberationsansnarrow,dejavusanscondensed,arialblack"

PANEL = (16, 17, 25)
PANEL_EDGE = (62, 64, 84)
SHADOW = (6, 6, 10)
KEY = (255, 0, 255)          # color key for see-through areas
MAX_MPH = 120                # speedometer scale


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class HUD:
    def __init__(self):
        f = pygame.font.SysFont
        self.label = f(UI_FONTS, 13, bold=True)
        self.small = f(UI_FONTS, 16, bold=True)
        self.body = f(UI_FONTS, 21, bold=True)
        self.big = f(DISPLAY_FONTS, 34, bold=True)
        self.huge = f(DISPLAY_FONTS, 96, bold=True)
        self.speed_font = f(DISPLAY_FONTS, 30, bold=True)
        self.tick_font = f(UI_FONTS, 11, bold=True)
        self.shown_mph = 0.0
        self._dial = None

    # ---------------------------------------------------------------- basics

    def text(self, surf, txt, font, color, pos, anchor="center", shadow=2):
        """Text with a thin dark outline and a soft drop shadow."""
        img = font.render(txt, True, color)
        rect = img.get_rect(**{anchor: pos})
        if shadow:
            dark = font.render(txt, True, SHADOW)
            for dx, dy in ((shadow, shadow), (-1, 0), (1, 0), (0, -1), (0, 1)):
                surf.blit(dark, rect.move(dx, dy))
        surf.blit(img, rect)
        return rect

    def spaced(self, surf, txt, font, color, center, spacing=4):
        """Letter-spaced text, for small caps-style labels."""
        imgs = [font.render(ch, True, color) for ch in txt]
        width = sum(i.get_width() for i in imgs) + spacing * (len(imgs) - 1)
        x = center[0] - width // 2
        for ch, img in zip(txt, imgs):
            shadow = font.render(ch, True, SHADOW)
            surf.blit(shadow, (x + 1, center[1] - img.get_height() // 2 + 1))
            surf.blit(img, (x, center[1] - img.get_height() // 2))
            x += img.get_width() + spacing

    def panel(self, surf, rect, accent=None, radius=9):
        rect = pygame.Rect(rect)
        pygame.draw.rect(surf, SHADOW, rect.move(0, 3), border_radius=radius)
        pygame.draw.rect(surf, PANEL, rect, border_radius=radius)
        pygame.draw.rect(surf, PANEL_EDGE, rect, 1, border_radius=radius)
        if accent:
            pygame.draw.rect(surf, accent, (rect.x + 5, rect.y + 7, 4, rect.h - 14), border_radius=2)
        return rect

    # ---------------------------------------------------------------- HUD pieces

    def cash(self, surf, amount):
        amt = self.big.render(f"${amount:,}", True, CASH)
        r = self.panel(surf, (12, 12, amt.get_width() + 36, 62), accent=CASH)
        self.text(surf, "CASH", self.label, TEXT_DIM, (r.x + 20, r.y + 9), "topleft", shadow=0)
        self.text(surf, f"${amount:,}", self.big, CASH, (r.x + 19, r.y + 22), "topleft")

    def wanted(self, surf, level, t):
        w = WANTED_MAX * 30 + 22
        r = self.panel(surf, (SCREEN_W // 2 - w // 2, 12, w, 40), radius=20)
        for i in range(WANTED_MAX):
            c = (r.x + 26 + i * 30, r.centery)
            if i < level:
                col = SIREN_RED if int(t * 6 + i) % 2 else SIREN_BLUE
                pygame.gfxdraw.filled_circle(surf, c[0], c[1], 11, mix(col, (0, 0, 0), 0.55))
                pygame.gfxdraw.filled_circle(surf, c[0], c[1], 9, col)
                pygame.gfxdraw.aacircle(surf, c[0], c[1], 9, col)
                pygame.gfxdraw.filled_circle(surf, c[0] - 3, c[1] - 3, 3, mix(col, (255, 255, 255), 0.7))
            else:
                pygame.gfxdraw.filled_circle(surf, c[0], c[1], 9, (34, 35, 46))
                pygame.gfxdraw.aacircle(surf, c[0], c[1], 9, (70, 72, 92))

    def bust_meter(self, surf, meter, t):
        w = 200
        r = self.panel(surf, (SCREEN_W // 2 - w // 2, 60, w, 40), accent=SIREN_BLUE)
        bar = pygame.Rect(r.x + 18, r.y + 26, w - 32, 6)
        pygame.draw.rect(surf, (40, 42, 56), bar, border_radius=3)
        fill = bar.copy()
        fill.w = int(bar.w * min(1.0, meter / BUST_TIME))
        if fill.w > 0:
            pygame.draw.rect(surf, SIREN_RED if int(t * 8) % 2 else SIREN_BLUE, fill, border_radius=3)
        self.text(surf, "GETTING BUSTED - MOVE!", self.label, TEXT, (r.centerx + 4, r.y + 13), shadow=0)

    def minimap_frame(self, surf, rect):
        self.panel(surf, rect.inflate(10, 10), radius=6)

    def mission(self, surf, text, secs, t):
        timer = f"{int(secs // 60)}:{int(secs % 60):02d}"
        msg = self.body.render(text, True, TEXT)
        tim = self.body.render(timer, True, TEXT)
        w = msg.get_width() + tim.get_width() + 70
        r = self.panel(surf, (SCREEN_W // 2 - w // 2, SCREEN_H - 58, w, 42), accent=ACCENT)
        self.text(surf, text, self.body, TEXT, (r.x + 20, r.centery), "midleft")
        chip = pygame.Rect(0, 0, tim.get_width() + 18, 28)
        chip.midright = (r.right - 8, r.centery)
        urgent = secs < 10 and int(t * 4) % 2
        pygame.draw.rect(surf, SIREN_RED if urgent else (40, 42, 58), chip, border_radius=6)
        self.text(surf, timer, self.body, TEXT, chip.center, shadow=0)

    def messages(self, surf, messages):
        for i, (txt, col, _) in enumerate(messages):
            img = self.body.render(txt, True, col)
            r = pygame.Rect(0, 0, img.get_width() + 40, 36)
            r.center = (SCREEN_W // 2, 128 + i * 44)
            self.panel(surf, r, accent=col, radius=18)
            self.text(surf, txt, self.body, col, (r.centerx + 4, r.centery))

    def recording(self, surf, player_id, turns, left, t):
        txt = f"REC  {player_id}   {turns} turns" + (f"   {left}" if left else "")
        img = self.small.render(txt, True, TEXT)
        r = self.panel(surf, (12, SCREEN_H - 50, img.get_width() + 44, 36), radius=18)
        dot = SIREN_RED if int(t * 2) % 2 else (110, 28, 28)
        pygame.gfxdraw.filled_circle(surf, r.x + 18, r.centery, 6, dot)
        pygame.gfxdraw.aacircle(surf, r.x + 18, r.centery, 6, dot)
        self.text(surf, txt, self.small, TEXT, (r.x + 32, r.centery), "midleft", shadow=0)

    # ---------------------------------------------------------------- speedometer

    def _angle(self, mph):
        """Dial angle in radians (math convention): 0 mph at bottom-left, max at bottom-right."""
        frac = max(0.0, min(1.0, mph / MAX_MPH))
        return math.radians(225 - 270 * frac)

    def _build_dial(self, radius):
        size = radius * 2 + 16
        s = pygame.Surface((size, size))
        s.fill(KEY)
        s.set_colorkey(KEY)
        c = size // 2
        pygame.gfxdraw.filled_circle(s, c, c + 3, radius + 7, SHADOW)          # drop shadow
        pygame.gfxdraw.filled_circle(s, c, c, radius + 7, (36, 38, 52))         # bezel
        pygame.gfxdraw.aacircle(s, c, c, radius + 7, (90, 94, 120))
        pygame.gfxdraw.filled_circle(s, c, c, radius + 2, (12, 13, 19))
        pygame.gfxdraw.filled_circle(s, c, c, radius, PANEL)                    # face
        for mph in range(0, MAX_MPH + 1, 5):
            a = self._angle(mph)
            major = mph % 20 == 0
            r1, r2 = radius - (13 if major else 8), radius - 3
            p1 = (c + r1 * math.cos(a), c - r1 * math.sin(a))
            p2 = (c + r2 * math.cos(a), c - r2 * math.sin(a))
            pygame.draw.line(s, (220, 222, 235) if major else (110, 112, 132), p1, p2, 2 if major else 1)
            if major:
                rn = radius - 25
                img = self.tick_font.render(str(mph), True, TEXT_DIM)
                s.blit(img, img.get_rect(center=(c + rn * math.cos(a), c - rn * math.sin(a))))
        return s

    def prompt(self, surf, key, text, color):
        """Context hint above the job bar, e.g. [E] Sell sports for $1,000."""
        img = self.body.render(text, True, color)
        keyw = self.small.size(key)[0] + 18 if key else 0
        w = img.get_width() + keyw + (40 if key else 30)
        r = self.panel(surf, (SCREEN_W // 2 - w // 2, SCREEN_H - 106, w, 38), radius=19)
        x = r.x + 14
        if key:
            cap = pygame.Rect(x, r.centery - 12, keyw, 24)
            pygame.draw.rect(surf, SHADOW, cap.move(0, 2), border_radius=5)
            pygame.draw.rect(surf, (230, 232, 240), cap, border_radius=5)
            self.text(surf, key, self.small, (20, 20, 28), cap.center, shadow=0)
            x = cap.right + 10
        self.text(surf, text, self.body, color, (x, r.centery), "midleft")

    def speedometer(self, surf, mph, top_mph, kind, dt, handbrake=False, value=None):
        radius = 66
        center = (SCREEN_W - radius - 24, SCREEN_H - radius - 24)
        self.shown_mph += (mph - self.shown_mph) * min(1.0, dt * 12)     # smooth needle
        if self._dial is None:
            self._dial = self._build_dial(radius)
        surf.blit(self._dial, self._dial.get_rect(center=center))
        cx, cy = center

        # colored speed arc: green -> yellow -> red
        r_out, r_in = radius - 4, radius - 10
        steps = int(self.shown_mph / MAX_MPH * 90)
        for k in range(steps):
            a0 = self._angle(k / 90 * MAX_MPH)
            a1 = self._angle((k + 1.2) / 90 * MAX_MPH)
            frac = k / 90
            col = mix((70, 225, 140), (255, 205, 60), frac * 2) if frac < 0.5 else \
                mix((255, 205, 60), (255, 70, 60), (frac - 0.5) * 2)
            pts = [(cx + r_out * math.cos(a0), cy - r_out * math.sin(a0)),
                   (cx + r_out * math.cos(a1), cy - r_out * math.sin(a1)),
                   (cx + r_in * math.cos(a1), cy - r_in * math.sin(a1)),
                   (cx + r_in * math.cos(a0), cy - r_in * math.sin(a0))]
            pygame.draw.polygon(surf, col, pts)

        # this car's top speed: small red marker on the rim
        a = self._angle(top_mph)
        tip = (cx + (radius + 1) * math.cos(a), cy - (radius + 1) * math.sin(a))
        side = math.pi / 2
        base = [(cx + (radius + 8) * math.cos(a) + 4 * math.cos(a + side),
                 cy - (radius + 8) * math.sin(a) - 4 * math.sin(a + side)),
                (cx + (radius + 8) * math.cos(a) - 4 * math.cos(a + side),
                 cy - (radius + 8) * math.sin(a) + 4 * math.sin(a + side))]
        pygame.draw.polygon(surf, SIREN_RED, [tip] + base)

        # needle with a short tail, then the hub
        a = self._angle(self.shown_mph)
        tip = (cx + (radius - 12) * math.cos(a), cy - (radius - 12) * math.sin(a))
        tail = (cx - 12 * math.cos(a), cy + 12 * math.sin(a))
        pygame.draw.line(surf, SHADOW, (tail[0] + 2, tail[1] + 2), (tip[0] + 2, tip[1] + 2), 4)
        pygame.draw.line(surf, (255, 96, 70), tail, tip, 3)
        pygame.gfxdraw.filled_circle(surf, cx, cy, 7, (200, 202, 215))
        pygame.gfxdraw.aacircle(surf, cx, cy, 7, (200, 202, 215))
        pygame.gfxdraw.filled_circle(surf, cx, cy, 3, (40, 42, 56))

        # digital readout in the open bottom of the dial
        self.text(surf, f"{self.shown_mph:.0f}", self.speed_font, TEXT, (cx, cy + 30), shadow=0)
        self.text(surf, "MPH", self.label, TEXT_DIM, (cx, cy + 52), shadow=0)

        # car name tag above the dial, with what it would sell for
        name = kind.upper()
        worth = f"${value:,}" if value else "$0"
        nw, ww = self.label.size(name)[0], self.label.size(worth)[0]
        r = pygame.Rect(0, 0, nw + ww + 36, 22)
        r.midbottom = (cx, cy - radius - 12)
        self.panel(surf, r, radius=11)
        self.text(surf, name, self.label, TEXT, (r.x + 12, r.centery), "midleft", shadow=0)
        self.text(surf, worth, self.label, CASH if value else TEXT_DIM, (r.right - 12, r.centery), "midright", shadow=0)
        if handbrake:
            hb = pygame.Rect(0, 0, 26, 18)
            hb.center = (cx + 40, cy + 40)
            pygame.draw.rect(surf, SIREN_RED, hb, border_radius=4)
            self.text(surf, "(P)", self.label, TEXT, hb.center, shadow=0)

    # ---------------------------------------------------------------- big screens

    def title(self, surf, name, t):
        surf.fill((105, 105, 105), special_flags=pygame.BLEND_RGB_MULT)        # darken the city
        y = SCREEN_H // 2 - 90 + math.sin(t * 2) * 4
        self.extruded(surf, name, self.huge, ACCENT, (SCREEN_W // 2, y))
        self.spaced(surf, "TAKE JOBS   STEAL CARS   LOSE THE COPS", self.small, TEXT, (SCREEN_W // 2, y + 74), 3)
        if int(t * 2) % 2 == 0:
            r = pygame.Rect(0, 0, 250, 42)
            r.center = (SCREEN_W // 2, y + 132)
            pygame.draw.rect(surf, SHADOW, r.move(0, 3), border_radius=21)
            pygame.draw.rect(surf, CASH, r, border_radius=21)
            self.text(surf, "PRESS ENTER TO START", self.small, (12, 30, 16), r.center, shadow=0)
        keys = [("W S", "drive"), ("A D", "steer"), ("SPACE", "handbrake"),
                ("E", "steal / sell"), ("R", "restart"), ("ESC", "quit")]
        self.keycaps(surf, keys, y + 200)

    def keycaps(self, surf, keys, y):
        items = []
        for caps, label in keys:
            capw = [self.label.size(c)[0] + 16 for c in caps.split()]
            items.append((caps.split(), capw, label, sum(capw) + 4 * (len(capw) - 1) + 8 + self.label.size(label)[0]))
        total = sum(i[3] for i in items) + 26 * (len(items) - 1)
        x = SCREEN_W // 2 - total // 2
        for caps, capw, label, width in items:
            for cap, w in zip(caps, capw):
                r = pygame.Rect(x, y - 12, w, 24)
                pygame.draw.rect(surf, SHADOW, r.move(0, 2), border_radius=5)
                pygame.draw.rect(surf, (50, 52, 68), r, border_radius=5)
                pygame.draw.rect(surf, (96, 100, 126), r, 1, border_radius=5)
                self.text(surf, cap, self.label, TEXT, r.center, shadow=0)
                x += w + 4
            x += 4
            self.text(surf, label, self.label, TEXT_DIM, (x, y), "midleft")
            x += self.label.size(label)[0] + 26

    def extruded(self, surf, txt, font, color, center, depth=7):
        """Big title text with a 3D block shadow."""
        dark = mix(color, (0, 0, 0), 0.6)
        base = font.render(txt, True, dark)
        rect = base.get_rect(center=center)
        black = font.render(txt, True, SHADOW)
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            surf.blit(black, rect.move(dx, dy))
        for k in range(depth, 0, -1):
            surf.blit(black if k == depth else base, rect.move(k, k))
        surf.blit(font.render(txt, True, color), rect)

    def banner(self, surf, title, subtitle, color):
        surf.fill((120, 120, 120), special_flags=pygame.BLEND_RGB_MULT)
        band = pygame.Rect(0, SCREEN_H // 2 - 90, SCREEN_W, 170)
        pygame.draw.rect(surf, PANEL, band)
        pygame.draw.rect(surf, color, (0, band.y, SCREEN_W, 3))
        pygame.draw.rect(surf, color, (0, band.bottom - 3, SCREEN_W, 3))
        self.extruded(surf, title, self.huge, color, (SCREEN_W // 2, band.centery - 22), depth=5)
        self.text(surf, subtitle, self.body, TEXT, (SCREEN_W // 2, band.bottom - 32))
