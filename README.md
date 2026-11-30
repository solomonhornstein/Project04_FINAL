# GTA7

A top-down city crime game in Python and pygame: take jobs from payphones, steal cars, and outrun police who hunt you with A* pathfinding.

## Run it

```
pip install pygame-ce
python main.py
```

`pygame-ce` is the community edition of pygame. The code still uses `import pygame`.

Tests: `pip install pytest`, then `python -m pytest tests`

## Controls

| Key | Action |
|---|---|
| W / S or arrows | Accelerate / brake and reverse |
| A / D | Steer |
| Space | Handbrake (sharper turns, skid marks) |
| E | Steal a parked car (stop next to it first) |
| R | Restart |
| Esc | Quit |

## How it plays

- **Jobs:** drive into a ringing payphone. Jobs are a *delivery* (pick up, then drop off before time runs out), a *getaway* (pick up the crew, the cops come after you, lose them, then reach the hideout), or a *rush* (cross town against the clock).
- **Wanted level (0 to 5 lights):** goes up if you ram a cop, get seen stealing a car, or start a getaway. More lights bring more police. It drops one step for every few seconds no cop can see you.
- **Busted:** if a cop is on you while you are nearly stopped, a meter fills. When it is full you are busted, lose a quarter of your cash, and restart at the station.

## Files

| File | What it does |
|---|---|
| `main.py` | Game loop, wanted level, busting, HUD, minimap |
| `city.py` | Generates the city grid (roads, blocks, parks, closed roads) and collision checks |
| `car.py` | Arcade car physics and car-to-car collisions |
| `police.py` | Police AI: patrol, then chase using A* that reruns every 0.6 s |
| `pathfinding.py` | A* search (to be replaced with my Project 1 implementation) |
| `missions.py` | Payphones and the three job types |
| `graphics.py` | All drawing (no image files) |
| `settings.py` | Tunable numbers: speeds, cop counts, timers, colors |

## Still to build

- [ ] Replace `pathfinding.py` with my own A* from Project 1
- [ ] Route prediction: police estimate where I am heading and set up roadblocks (Project 2 idea)
- [ ] Q-learning dispatcher: learns where to send police units (Project 3 idea)
- [ ] Results: measure how much prediction and learning raise the bust rate

## AI use

Per the honor code: the starting version of this game (city generation, car physics, police chase AI, missions, graphics and tests) was written with Claude (Anthropic). <!-- Update this section as the project changes: say which parts you wrote yourself and what Claude helped with. -->
