"""Can an AI trained on bot drivers predict which way a real human turns?

Run:  python experiment.py
      (needs data/bot/bot_data.csv from generate_bot_data.py,
       and human sessions in data/human/*.csv from  python main.py --player P1)

What it does
  1. Loads every recorded decision (one row = one turn at an intersection).
  2. Trains logistic regression on BOT decisions.
  3. Scores it on bot decisions it never saw, and on each human player.
  4. Trains logistic regression on HUMANS, leaving one player out each time,
     and scores it on the player it left out.
  5. Compares against two simple rules: "always go straight" and
     "follow the shortest route".
  6. If data/rlbot/rl_data.csv exists (Q-learning bot, from
     generate_bot_data.py --driver rl), also trains on THAT bot and asks:
     does a bot that learned from rewards predict humans better?
  7. Paired test (McNemar): on the SAME human turns, is one model really
     better than another, or could the difference be luck?
  8. Splits human turns by situation: on a job (destination known) vs not
     (destination guessed), and chased vs not chased.
Writes results/results.md, results/accuracy.png and results/coefficients.csv.
"""

import argparse
import csv
import math
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from decisions import FEATURES, TURNS

ROOT = Path(__file__).parent
RESULTS = ROOT / "results"
METHODS = ["Always straight", "Shortest route rule", "LR trained on bots",
           "LR trained on RL bot", "LR trained on other humans"]


# ------------------------------------------------------------------ data

def load(paths):
    """Read decision CSVs into feature matrix X, labels y (0-3) and player ids."""
    X, y, players = [], [], []
    for path in paths:
        with open(path, newline="") as f:
            for row in csv.DictReader(f):
                X.append([float(row[name]) for name in FEATURES])
                y.append(TURNS.index(row["turn"]))
                players.append(row["player"])
    return np.array(X), np.array(y), np.array(players)


def col(X, name):
    return X[:, FEATURES.index(name)]


def open_mask(X):
    """Which turns are physically possible at each decision: [straight, right, back, left]."""
    return np.column_stack([col(X, "open_straight"), col(X, "open_right"),
                            np.ones(len(X)), col(X, "open_left")])


# ------------------------------------------------------------------ predictors

def rule_straight(X):
    p = np.zeros((len(X), 4))
    p[:, 0] = 1
    return p


def rule_shortest_path(X):
    """Predict exactly the turn the shortest route takes."""
    return X[:, [FEATURES.index(f"path_{t}") for t in TURNS]].astype(float)


def train(X, y):
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=1.0))
    model.fit(X, y)
    return model


def predict(model, X):
    """Turn probabilities, with impossible exits set to zero."""
    raw = model.predict_proba(X)
    p = np.zeros((len(X), 4))
    p[:, model.classes_] = raw              # a class the model never saw stays at 0
    p *= open_mask(X)
    p += 1e-6                               # never exactly 0 (log loss would blow up)
    return p / p.sum(axis=1, keepdims=True)


# ------------------------------------------------------------------ scoring

def accuracy(p, y):
    return float(np.mean(p.argmax(axis=1) == y))


def log_loss(p, y):
    """Average surprise at the true answer. Lower is better; guessing among
    4 turns at random scores log(4) = 1.39."""
    return float(-np.mean(np.log(np.clip(p[np.arange(len(y)), y], 1e-6, 1))))


def mcnemar(right_a, right_b):
    """Exact McNemar test for two models scored on the same decisions.

    Only turns where exactly one model was right carry information:
      b = A right, B wrong      c = A wrong, B right
    If the models were equally good, each of those turns would be a coin
    flip, so b ~ Binomial(b + c, 0.5). The p-value is the chance of a split
    at least this lopsided by luck alone (two-sided).
    """
    b = int(np.sum(right_a & ~right_b))
    c = int(np.sum(~right_a & right_b))
    n = b + c
    if n == 0:
        return b, c, 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return b, c, min(1.0, 2 * tail)


def wilson(acc, n, z=1.96):
    """95% confidence interval for an accuracy measured on n decisions."""
    if n == 0:
        return (0.0, 0.0)
    centre = (acc + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(acc * (1 - acc) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


def fmt(acc, n):
    lo, hi = wilson(acc, n)
    return f"{acc:.0%} ({lo:.0%}-{hi:.0%})"


# ------------------------------------------------------------------ experiment

def main(human_dir):
    RESULTS.mkdir(exist_ok=True)
    Xb, yb, pb = load([ROOT / "data" / "bot" / "bot_data.csv"])
    human_files = sorted(Path(human_dir).glob("*.csv"))
    Xh, yh, ph = load(human_files) if human_files else (np.empty((0, len(FEATURES))), np.array([], int), np.array([]))

    # Bot runs split by run, so the test runs were never seen in training
    runs = sorted(set(pb))
    test_runs = set(runs[-2:])
    is_test = np.isin(pb, list(test_runs))
    bot_model = train(Xb[~is_test], yb[~is_test])

    # Q-learning bot (optional): same split by run
    rl_file = ROOT / "data" / "rlbot" / "rl_data.csv"
    rl_model = None
    if rl_file.exists():
        Xr, yr, pr = load([rl_file])
        rl_runs = sorted(set(pr))
        rl_test = np.isin(pr, rl_runs[-2:])
        rl_model = train(Xr[~rl_test], yr[~rl_test])

    rows = []        # (group, n, {method: (accuracy, log loss or None)})

    def score_group(name, X, y, extra=None):
        methods = {
            "Always straight": (rule_straight(X), False),
            "Shortest route rule": (rule_shortest_path(X), False),
            "LR trained on bots": (predict(bot_model, X), True),
        }
        if rl_model is not None:
            methods["LR trained on RL bot"] = (predict(rl_model, X), True)
        if extra is not None:
            methods["LR trained on other humans"] = (extra, True)
        scores = {m: (accuracy(p, y), log_loss(p, y) if ll else None) for m, (p, ll) in methods.items()}
        rows.append((name, len(y), scores))

    score_group("Bots (held-out runs)", Xb[is_test], yb[is_test])
    if rl_model is not None:
        score_group("RL bot (held-out runs)", Xr[rl_test], yr[rl_test])

    players = sorted(set(ph))
    loo_pred = {}
    if len(players) >= 2:            # leave-one-player-out: train on everyone else
        for player in players:
            m = ph == player
            loo_pred[player] = predict(train(Xh[~m], yh[~m]), Xh[m])
    for player in players:
        m = ph == player
        score_group(f"Human {player}", Xh[m], yh[m], loo_pred.get(player))
    paired, situations = [], []
    if players:
        all_loo = np.vstack([loo_pred[p] for p in players]) if loo_pred else None
        order = np.concatenate([np.where(ph == p)[0] for p in players])
        score_group("All humans", Xh[order], yh[order], all_loo)

        # every method's predictions for all human turns, in the same order
        Xa, ya = Xh[order], yh[order]
        preds = {"Always straight": rule_straight(Xa),
                 "Shortest route rule": rule_shortest_path(Xa),
                 "LR trained on bots": predict(bot_model, Xa)}
        if rl_model is not None:
            preds["LR trained on RL bot"] = predict(rl_model, Xa)
        if all_loo is not None:
            preds["LR trained on other humans"] = all_loo
        right = {m: p.argmax(axis=1) == ya for m, p in preds.items()}

        # ---- paired comparisons on the same turns
        pairs = [("LR trained on RL bot", "LR trained on bots"),
                 ("LR trained on RL bot", "Always straight"),
                 ("LR trained on bots", "Always straight"),
                 ("LR trained on other humans", "LR trained on RL bot"),
                 ("LR trained on other humans", "Always straight")]
        for a, b in pairs:
            if a in right and b in right:
                n_ab, n_ba, p = mcnemar(right[a], right[b])
                paired.append((a, b, float(right[a].mean()), float(right[b].mean()), n_ab, n_ba, p))

        # ---- results by situation
        groups = [("On a job (destination known)", col(Xa, "on_job") == 1),
                  ("No job (destination guessed)", col(Xa, "on_job") == 0),
                  ("Not wanted", col(Xa, "wanted") == 0),
                  ("Wanted (being chased)", col(Xa, "wanted") > 0)]
        for name, mask in groups:
            n = int(mask.sum())
            if n == 0:
                situations.append((name, 0, None, {}))
                continue
            follow = float(np.mean(rule_shortest_path(Xa[mask]).argmax(axis=1) == ya[mask]))
            accs = {m: float(r[mask].mean()) for m, r in right.items()}
            situations.append((name, n, follow, accs))

    # ---- descriptive facts about the drivers themselves
    facts = []
    drivers = [("Bots", Xb, yb)]
    if rl_model is not None:
        drivers.append(("RL bot", Xr, yr))
    if players:
        drivers.append(("Humans", Xh, yh))
    for name, X, y in drivers:
        follow = accuracy(rule_shortest_path(X), y)
        cops_ahead = col(X, "cops_straight") > 0
        straight_cops = np.mean(y[cops_ahead] == 0) if cops_ahead.any() else float("nan")
        straight_clear = np.mean(y[~cops_ahead] == 0) if (~cops_ahead).any() else float("nan")
        mix = Counter(TURNS[i] for i in y)
        facts.append((name, len(y), follow, straight_cops, int(cops_ahead.sum()), straight_clear,
                      ", ".join(f"{t} {mix[t] / len(y):.0%}" for t in TURNS)))

    # ---- what each model pays attention to
    coef_rows = coefficient_table(bot_model, "bots")
    if rl_model is not None:
        coef_rows += coefficient_table(rl_model, "RL bot")
    if len(players) >= 1 and len(set(yh)) > 1:
        coef_rows += coefficient_table(train(Xh, yh), "humans")
    with open(RESULTS / "coefficients.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["trained_on", "turn", "feature", "weight"])
        w.writerows(coef_rows)

    write_report(rows, facts, coef_rows, len(Xb), len(set(pb)), players, human_files, paired, situations)
    make_chart(rows)
    print((RESULTS / "results.md").read_text())


def coefficient_table(model, label):
    """Logistic regression weights (on standardized features), per turn."""
    lr = model.named_steps["logisticregression"]
    out = []
    for k, cls in enumerate(lr.classes_):
        for name, w in zip(FEATURES, lr.coef_[k]):
            out.append([label, TURNS[cls], name, round(float(w), 3)])
    return out


# ------------------------------------------------------------------ output

def write_report(rows, facts, coef_rows, n_bot, n_bot_runs, players, human_files, paired=(), situations=()):
    methods = METHODS
    lines = [f"# Results ({date.today()})", "",
             f"Bot data: {n_bot} decisions from {n_bot_runs} runs. "
             f"Human data: {len(players)} player(s), {len(human_files)} session file(s).", "",
             "## Accuracy: how often the predicted turn was the real turn",
             "Brackets = 95% confidence interval. Log loss in the second table (lower = better).", "",
             "| Tested on | n | " + " | ".join(methods) + " |",
             "|---|---|" + "---|" * len(methods)]
    for name, n, scores in rows:
        cells = [fmt(scores[m][0], n) if m in scores else "-" for m in methods]
        lines.append(f"| {name} | {n} | " + " | ".join(cells) + " |")
    ll_methods = [m for m in methods if m.startswith("LR")]
    lines += ["", "| Tested on | " + " | ".join(ll_methods) + " |", "|---|" + "---|" * len(ll_methods)]
    for name, n, scores in rows:
        cells = []
        for m in ll_methods:
            v = scores.get(m, (None, None))[1]
            cells.append("-" if v is None else f"{v:.3f}")
        lines.append(f"| {name} | " + " | ".join(cells) + " |")

    if paired:
        lines += ["", "## Is the difference real? Paired test on the same human turns (McNemar)",
                  "Only turns where one model was right and the other wrong count. "
                  "p < 0.05: unlikely to be luck.", "",
                  "| A | B | A accuracy | B accuracy | A right, B wrong | B right, A wrong | p-value | Verdict |",
                  "|---|---|---|---|---|---|---|---|"]
        for a, b, acc_a, acc_b, n_ab, n_ba, p in paired:
            verdict = ("A better" if acc_a > acc_b else "B better") if p < 0.05 else "could be luck"
            lines.append(f"| {a} | {b} | {acc_a:.0%} | {acc_b:.0%} | {n_ab} | {n_ba} | {p:.3f} | {verdict} |")

    if situations:
        cols = [m for m in METHODS if any(m in s[3] for s in situations)]
        lines += ["", "## Human turns by situation", "",
                  "| Situation | n | Follows shortest route | " + " | ".join(cols) + " |",
                  "|---|---|---|" + "---|" * len(cols)]
        for name, n, follow, accs in situations:
            if n == 0:
                lines.append(f"| {name} | 0 | - | " + " | ".join("-" for _ in cols) + " |")
                continue
            cells = [fmt(accs[m], n) if m in accs else "-" for m in cols]
            lines.append(f"| {name} | {n} | {follow:.0%} | " + " | ".join(cells) + " |")

    lines += ["", "## The drivers", "",
              "| Driver | Decisions | Follows shortest route | Goes straight with a cop ahead | (n) | Goes straight, no cop ahead | Turn mix |",
              "|---|---|---|---|---|---|---|"]
    for name, n, follow, s_cop, n_cop, s_clear, mix in facts:
        lines.append(f"| {name} | {n} | {follow:.0%} | {s_cop:.0%} | {n_cop} | {s_clear:.0%} | {mix} |")

    lines += ["", "## Strongest clues each model learned (|weight|, standardized features)", ""]
    for label in ("bots", "RL bot", "humans"):
        mine = [r for r in coef_rows if r[0] == label]
        if not mine:
            continue
        top = defaultdict(float)
        for _, _, feat, w in mine:
            top[feat] = max(top[feat], abs(w))
        best = sorted(top.items(), key=lambda kv: -kv[1])[:6]
        lines.append(f"- Trained on {label}: " + ", ".join(f"{f} ({w:.2f})" for f, w in best))
    (RESULTS / "results.md").write_text("\n".join(lines) + "\n")


def make_chart(rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    methods = METHODS
    colors = ["#b0b0b0", "#7a9cc6", "#2f5d9e", "#8e44ad", "#e07b39"]
    names = [r[0] for r in rows]
    fig, ax = plt.subplots(figsize=(max(7, 1.9 * len(rows) + 2), 4.4))
    width = 0.16
    for k, (m, c) in enumerate(zip(methods, colors)):
        xs, hs, errs = [], [], [[], []]
        for i, (_, n, scores) in enumerate(rows):
            if m in scores:
                acc = scores[m][0]
                lo, hi = wilson(acc, n)
                xs.append(i + (k - (len(methods) - 1) / 2) * width)
                hs.append(acc)
                errs[0].append(acc - lo)
                errs[1].append(hi - acc)
        if xs:
            ax.bar(xs, hs, width, yerr=errs, capsize=2, color=c, label=m)
    ax.set_xticks(range(len(rows)))
    ax.set_xticklabels(names, rotation=15)
    ax.set_ylim(0, 1)
    ax.set_ylabel("Turns predicted correctly")
    ax.set_title("Can a model trained on bots predict human drivers?")
    ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=3, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(RESULTS / "accuracy.png", dpi=150)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--human-dir", default=str(ROOT / "data" / "human"))
    main(parser.parse_args().human_dir)
