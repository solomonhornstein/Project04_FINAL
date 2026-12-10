"""Let a bot play GTA7 with no window and record its decisions.

Run:  python generate_bot_data.py                 shortest-route bot -> data/bot/bot_data.csv
      python generate_bot_data.py --driver rl     Q-learning bot     -> data/rlbot/rl_data.csv
      (the Q-learning bot needs q_table.pkl from train_rl.py)

Both use the same game seeds, so they face the same cities, jobs and traffic.
Files are overwritten each time.
"""

import argparse
import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")    # no window needed
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pickle

from main import Game
from bot_driver import BotDriver
from rl_driver import RLDriver
from decisions import DecisionRecorder

ROOT = Path(__file__).parent
OUT = ROOT / "data" / "bot" / "bot_data.csv"
RL_OUT = ROOT / "data" / "rlbot" / "rl_data.csv"
DT = 1 / 30


def play(run, minutes, seed, driver="bot", out=None):
    out = out or (RL_OUT if driver == "rl" else OUT)
    game = Game(seed=seed + run)
    game.state = "playing"
    if driver == "rl":
        with open(ROOT / "q_table.pkl", "rb") as f:
            q = pickle.load(f)
        bot = RLDriver(q=q, epsilon=0.0, learn=False)     # use what it learned; no exploring
        name, source = f"rl{run}", "rlbot"
    else:
        bot = BotDriver()
        name, source = f"bot{run}", "bot"
    game.recorder = DecisionRecorder(out, player=name, source=source)
    busts = 0
    for _ in range(int(minutes * 60 / DT)):
        if game.state == "busted":
            if driver == "rl":
                bot.on_busted(game)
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
    parser.add_argument("--driver", choices=["bot", "rl"], default="bot")
    args = parser.parse_args()

    out = RL_OUT if args.driver == "rl" else OUT
    if out.exists():
        out.unlink()
    total = 0
    for run in range(args.runs):
        rows, jobs, busts, rescues = play(run, args.minutes, args.seed, args.driver)
        total += rows
        print(f"run {run}: {rows} decisions, {jobs} jobs done, {busts} busts, {rescues} rescues")
    print(f"saved {total} decisions to {out}")
