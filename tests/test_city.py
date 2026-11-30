"""Run from the heatcity folder:  python -m pytest tests"""
import os, sys
from collections import deque
from pathlib import Path
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from city import City
from pathfinding import astar, manhattan
from settings import ROAD


def test_roads_are_all_connected():
    city = City()
    start = city.road_cells[0]
    seen, q = {start}, deque([start])
    while q:
        for n in city.road_neighbors(q.popleft()):
            if n not in seen:
                seen.add(n); q.append(n)
    assert len(seen) == len(city.road_cells)


def test_city_has_dead_ends_and_parks():
    city = City()
    assert city.closed_segments, "expected some closed roads so A* has to route around"
    assert city.parks


def test_astar_finds_shortest_path():
    city = City()
    a, b = city.road_cells[0], city.road_cells[-1]
    path = astar(a, b, city.road_neighbors)
    assert path[0] == a and path[-1] == b
    assert all(city.tile(c) == ROAD for c in path)
    assert all(manhattan(p, q) == 1 for p, q in zip(path, path[1:]))
    assert len(path) - 1 >= manhattan(a, b)


def test_astar_no_path():
    assert astar((0, 0), (5, 5), lambda c: []) == []


def test_nearest_road():
    city = City()
    for cell in [(10, 10), (5, 30), (city.size // 2, city.size // 2)]:
        assert city.tile(city.nearest_road(cell)) == ROAD
