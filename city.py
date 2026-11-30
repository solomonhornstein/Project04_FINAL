"""The city map: a grid of roads, sidewalks, buildings, parks and water.

All game logic works in tile coordinates (col, row). Drawing lives in
graphics.py, so this file can be tested without a window.
"""

import random
from collections import deque

import pygame
from settings import (TILE, BLOCK, BLOCKS, WATER, SEED, CLOSED_ROAD_CHANCE,
                      PARK_CHANCE, ROAD, SIDEWALK, BUILDING, PARK, WATER_T, SOLID)


class City:
    def __init__(self, seed=SEED):
        self.rng = random.Random(seed)
        self.size = BLOCKS * BLOCK + 2 + 2 * WATER
        n = self.size
        self.tiles = [[WATER_T] * n for _ in range(n)]

        # Road bands every BLOCK tiles; a sidewalk ring around each block.
        for y in range(WATER, n - WATER):
            for x in range(WATER, n - WATER):
                ox, oy = (x - WATER) % BLOCK, (y - WATER) % BLOCK
                if ox < 2 or oy < 2:
                    t = ROAD
                elif ox in (2, BLOCK - 1) or oy in (2, BLOCK - 1):
                    t = SIDEWALK
                else:
                    t = BUILDING
                self.tiles[y][x] = t

        # Each block: (x0, y0) = its top-left sidewalk tile; interior is 4x4.
        self.blocks = [(WATER + bx * BLOCK + 2, WATER + by * BLOCK + 2)
                       for by in range(BLOCKS) for bx in range(BLOCKS)]
        self.parks = []
        self.building_rects = []      # (x, y, w, h) in tiles, for drawing rooftops
        for x0, y0 in self.blocks:
            if self.rng.random() < PARK_CHANCE:
                self.parks.append((x0, y0))
                for y in range(y0 + 1, y0 + 5):
                    for x in range(x0 + 1, x0 + 5):
                        self.tiles[y][x] = PARK
            else:
                self.building_rects += self._split_block(x0 + 1, y0 + 1)

        self.closed_segments = []
        self._close_some_roads()

        self.road_cells = [(x, y) for y in range(n) for x in range(n)
                           if self.tiles[y][x] == ROAD]
        self.road_set = set(self.road_cells)
        self.curb_spots = self._find_curb_spots()

    # ---------------------------------------------------------------- generation

    def _split_block(self, x, y):
        """Split a 4x4 block interior into one to four buildings."""
        r = self.rng.random()
        if r < 0.3:
            return [(x, y, 4, 4)]
        if r < 0.55:
            return [(x, y, 4, 2), (x, y + 2, 4, 2)]
        if r < 0.8:
            return [(x, y, 2, 4), (x + 2, y, 2, 4)]
        return [(x, y, 2, 2), (x + 2, y, 2, 2), (x, y + 2, 2, 2), (x + 2, y + 2, 2, 2)]

    def _close_some_roads(self):
        """Build over some inner road segments so the city has dead ends.
        A closure is undone if it would cut the road network in two."""
        for j in range(1, BLOCKS):              # inner road bands only
            for k in range(BLOCKS):
                for horizontal in (True, False):
                    if self.rng.random() > CLOSED_ROAD_CHANCE:
                        continue
                    if horizontal:   # segment of a horizontal road band
                        rect = (WATER + k * BLOCK + 2, WATER + j * BLOCK, BLOCK - 2, 2)
                    else:
                        rect = (WATER + j * BLOCK, WATER + k * BLOCK + 2, 2, BLOCK - 2)
                    cells = [(x, y) for x in range(rect[0], rect[0] + rect[2])
                             for y in range(rect[1], rect[1] + rect[3])]
                    for x, y in cells:
                        self.tiles[y][x] = BUILDING
                    if self._roads_connected():
                        self.closed_segments.append(rect)
                        self.building_rects.append(rect)
                    else:
                        for x, y in cells:
                            self.tiles[y][x] = ROAD

    def _roads_connected(self):
        roads = [(x, y) for y in range(self.size) for x in range(self.size)
                 if self.tiles[y][x] == ROAD]
        seen, queue = {roads[0]}, deque([roads[0]])
        while queue:
            for nxt in self.road_neighbors(queue.popleft()):
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append(nxt)
        return len(seen) == len(roads)

    def _find_curb_spots(self):
        """Road tiles next to a sidewalk and away from intersections: (cell, angle)."""
        spots = []
        for x, y in self.road_cells:
            ox, oy = (x - WATER) % BLOCK, (y - WATER) % BLOCK
            if ox < 2 and oy < 2:
                continue                                   # intersection
            if self.tile((x, y - 1)) == SIDEWALK or self.tile((x, y + 1)) == SIDEWALK:
                spots.append(((x, y), 0.0))                # horizontal road
            elif self.tile((x - 1, y)) == SIDEWALK or self.tile((x + 1, y)) == SIDEWALK:
                spots.append(((x, y), 1.5708))             # vertical road
        return spots

    # ---------------------------------------------------------------- queries

    def in_bounds(self, cell):
        return 0 <= cell[0] < self.size and 0 <= cell[1] < self.size

    def tile(self, cell):
        return self.tiles[cell[1]][cell[0]] if self.in_bounds(cell) else WATER_T

    def is_solid(self, cell):
        return self.tile(cell) in SOLID

    def road_neighbors(self, cell):
        x, y = cell
        for nxt in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if self.tile(nxt) == ROAD:
                yield nxt

    def nearest_road(self, cell):
        """Closest road tile to `cell` (breadth-first over drivable tiles)."""
        if self.tile(cell) == ROAD:
            return cell
        seen, queue = {cell}, deque([cell])
        while queue:
            x, y = queue.popleft()
            for nxt in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if nxt in seen or not self.in_bounds(nxt):
                    continue
                if self.tile(nxt) == ROAD:
                    return nxt
                seen.add(nxt)
                queue.append(nxt)
        return self.road_cells[0]

    def collides(self, pos, radius):
        """Does a circle at `pos` (pixels) overlap a solid tile?"""
        cx, cy = int(pos[0] // TILE), int(pos[1] // TILE)
        for ty in range(cy - 1, cy + 2):
            for tx in range(cx - 1, cx + 2):
                if self.is_solid((tx, ty)):
                    nx = max(tx * TILE, min(pos[0], tx * TILE + TILE))
                    ny = max(ty * TILE, min(pos[1], ty * TILE + TILE))
                    if (pos[0] - nx) ** 2 + (pos[1] - ny) ** 2 < radius * radius:
                        return True
        return False

    def line_of_sight(self, a, b, step=14):
        """True if no solid tile lies on the straight line between two pixel points."""
        a, b = pygame.Vector2(a), pygame.Vector2(b)
        dist = a.distance_to(b)
        if dist == 0:
            return True
        for i in range(1, int(dist // step) + 1):
            p = a.lerp(b, i * step / dist)
            if self.is_solid((int(p.x // TILE), int(p.y // TILE))):
                return False
        return True

    def sidewalks_next_to_road(self):
        return [(x, y) for y in range(self.size) for x in range(self.size)
                if self.tiles[y][x] == SIDEWALK
                and any(n in self.road_set for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))]

    @staticmethod
    def center(cell):
        return pygame.Vector2(cell[0] * TILE + TILE / 2, cell[1] * TILE + TILE / 2)

    @staticmethod
    def cell_of(pos):
        return (int(pos[0] // TILE), int(pos[1] // TILE))

    @property
    def pixel_size(self):
        return self.size * TILE
