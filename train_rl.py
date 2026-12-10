"""Train the Q-learning driver by letting it play GTA7 with no window.

Run:  python train_rl.py                  (default: 40 episodes x 5 game-minutes)
      python train_rl.py --episodes 60

Each episode is a fresh game (different seed). Exploration (epsilon) starts
high and shrinks, so early on the driver tries random turns and later it
mostly uses what it learned.

Writes q_table.pkl and results/rl_training.png / rl_training.csv.
"""

import argparse
import csv
import os
import pickle
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from main import Game
from rl_driver import RLDriver

ROOT = Path(__file__).parent
Q_FILE = ROOT / "q_table.pkl"
DT = 1 / 30


def run_episode(driver, seed, minutes, recorder=None):
    game = Game(seed=seed)
    game.state = "playing"
    game.recorder = recorder
    driver.reset_episode()
    busts = 0
    for _ in range(int(minutes * 60 / DT)):
        if game.state == "busted":
            driver.on_busted(game)
            game.respawn()
            busts += 1
        throttle, steer, handbrake = driver.controls(game, DT)
        game.step(DT, throttle, steer, handbrake)
    driver._close_step(game, None, terminal_reward=0.0)
    return {"reward": driver.total_reward, "jobs": game.missions.completed, "busts": busts,
            "decisions": driver.decisions, "cash": game.cash}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--episodes", type=int, default=40)
    parser.add_argument("--minutes", type=float, default=5)
    parser.add_argument("--alpha", type=float, default=0.3)
    parser.add_argument("--gamma", type=float, default=0.9)
    args = parser.parse_args()

    driver = RLDriver(alpha=args.alpha, gamma=args.gamma, learn=True, seed=7)
    log = []
    for ep in range(args.episodes):
        # exploration: 0.3 at the start, down to 0.05 by the end
        driver.epsilon = max(0.05, 0.3 * (1 - ep / max(1, args.episodes - 1)))
        stats = run_episode(driver, seed=1000 + ep, minutes=args.minutes)
        stats.update(episode=ep, epsilon=round(driver.epsilon, 3), states=len(driver.q))
        log.append(stats)
        print(f"episode {ep:3d}  eps {driver.epsilon:.2f}  reward {stats['reward']:8.1f}  "
              f"jobs {stats['jobs']:2d}  busts {stats['busts']:2d}  decisions {stats['decisions']:3d}  "
              f"states {stats['states']}")

    with open(Q_FILE, "wb") as f:
        pickle.dump(driver.q, f)
    (ROOT / "results").mkdir(exist_ok=True)
    with open(ROOT / "results" / "rl_training.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(log[0].keys()))
        w.writeheader()
        w.writerows(log)
    plot(log, args.minutes)
    print(f"saved {Q_FILE.name} ({len(driver.q)} states) and results/rl_training.png")


def plot(log, minutes):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    eps = [r["episode"] for r in log]

    def smooth(values, k=5):
        return [sum(values[max(0, i - k + 1):i + 1]) / len(values[max(0, i - k + 1):i + 1])
                for i in range(len(values))]

    fig, axes = plt.subplots(1, 3, figsize=(12, 3.6))
    for ax, key, title, color in zip(axes, ["reward", "jobs", "busts"],
                                     ["Reward per episode", "Jobs finished", "Times busted"],
                                     ["#2f5d9e", "#3a9a5b", "#c0392b"]):
        vals = [r[key] for r in log]
        ax.plot(eps, vals, color=color, alpha=0.3, lw=1)
        ax.plot(eps, smooth(vals), color=color, lw=2.2, label="5-episode average")
        ax.set_title(title)
        ax.set_xlabel(f"Episode ({minutes:g} game-minutes each)")
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].legend(fontsize=8, frameon=False)
    fig.suptitle("Q-learning driver: training", fontweight="bold")
    fig.tight_layout()
    fig.savefig(ROOT / "results" / "rl_training.png", dpi=150)


if __name__ == "__main__":
    main()
