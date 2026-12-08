"""Let the bot play GTA7 with no window and record its decisions.

Run:  python generate_bot_data.py
      python generate_bot_data.py --runs 8 --minutes 10 --seed 1

Writes data/bot/bot_data.csv (overwritten each time).
"""

import argparse
import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")    # no window needed
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from main import Game
from bot_driver import BotDriver
from decisions import DecisionRecorder

OUT = Path(__file__).parent / "data" / "bot" / "bot_data.csv"
DT = 1 / 30


def play(run, minutes, seed):
    game = Game(seed=seed + run)
    game.state = "playing"
    game.recorder = DecisionRecorder(OUT, player=f"bot{run}", source="bot")
    bot = BotDriver()
    busts = 0
    for _ in range(int(minutes * 60 / DT)):
        if game.state == "busted":
            game.respawn()
            busts += 1
        throttle, steer, handbrake = bot.controls(game, DT)
        game.step(DT, throttle, steer, handbrake)
    rows = len(game.recorder.rows)
    game.recorder.close()
    return rows, game.missions.completed, busts, bot.rescues


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=8)
    parser.add_argument("--minutes", type=float, default=10, help="game minutes per run")
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()

    if OUT.exists():
        OUT.unlink()
    total = 0
    for run in range(args.runs):
        rows, jobs, busts, rescues = play(run, args.minutes, args.seed)
        total += rows
        print(f"run {run}: {rows} decisions, {jobs} jobs done, {busts} busts, {rescues} rescues")
    print(f"saved {total} decisions to {OUT}")
