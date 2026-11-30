"""A* search on the road grid.

This is a placeholder so the game runs. Swap in your own A* from Project 1
(same idea: open set as a heap, g_score dict, Manhattan heuristic, tie-break
on h). The police code only needs astar(start, goal, neighbors) to return a
list of cells from start to goal, or [] if there is no path.
"""

import heapq


def manhattan(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def astar(start, goal, neighbors, heuristic=manhattan):
    """Return the shortest path [start, ..., goal] or [] if unreachable.

    neighbors(cell) -> iterable of adjacent walkable cells (cost 1 each).
    Ties on f are broken by smaller h, which keeps the search from flooding
    every equally good cell (the fix from Project 1).
    """
    if start == goal:
        return [start]
    open_heap = [(heuristic(start, goal), heuristic(start, goal), start)]
    came_from = {}
    g_score = {start: 0}
    closed = set()

    while open_heap:
        _, _, current = heapq.heappop(open_heap)
        if current == goal:
            path = [current]
            while current in came_from:
                current = came_from[current]
                path.append(current)
            return path[::-1]
        if current in closed:
            continue
        closed.add(current)

        for nxt in neighbors(current):
            tentative = g_score[current] + 1
            if tentative < g_score.get(nxt, float("inf")):
                g_score[nxt] = tentative
                came_from[nxt] = current
                h = heuristic(nxt, goal)
                heapq.heappush(open_heap, (tentative + h, h, nxt))
    return []
