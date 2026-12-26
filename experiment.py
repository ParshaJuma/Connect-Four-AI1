"""AI vs AI experiment.

Every pair of heuristics (including a heuristic against itself) plays N games.
Minimax is deterministic, so to avoid N identical games each game starts with a
few random opening moves. Every opening is played twice with the two agents
swapping sides, which makes the comparison fair.

Can be run without the interface:   python experiment.py --games 100 --depth 5
"""

import argparse
import csv
import itertools
import multiprocessing
import os
import random
from concurrent.futures import ProcessPoolExecutor, as_completed

from ai import MinimaxAI
from board import Board
from heuristics import HEURISTICS

OPENING_MOVES = 4
RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")


def random_opening(seed):
    rng = random.Random(seed)
    board = Board()
    for _ in range(OPENING_MOVES):
        board.play(rng.choice(board.valid_moves()))
    return board.history


def play_game(job):
    """Play one game. job = (name_a, name_b, game_number, depth, seed)."""
    name_a, name_b, number, depth, seed = job
    opening_seed = seed + number // 2
    a_first = number % 2 == 0
    agents = [MinimaxAI(name_a, depth, random.Random(seed * 7 + number)),
              MinimaxAI(name_b, depth, random.Random(seed * 13 + number))]
    order = [0, 1] if a_first else [1, 0]      # order[side] -> agent index

    board = Board()
    for col in random_opening(opening_seed):
        board.play(col)

    times, moves = [0.0, 0.0], [0, 0]
    while not board.is_over():
        index = order[board.turn]
        board.play(agents[index].choose_move(board))
        times[index] += agents[index].last_time
        moves[index] += 1

    winner = board.winner()
    result = None if winner is None else order[winner]   # 0 = A, 1 = B
    return {"a": name_a, "b": name_b, "game": number + 1, "a_first": a_first,
            "winner": result, "first_player_won": winner == 0,
            "times": times, "moves": moves,
            "history": "".join(str(c + 1) for c in board.history)}


def run_experiment(games=100, depth=5, seed=2026, progress=None, stop=None):
    """Run all matchups. Returns (matchups, standings) or None if stopped."""
    names = list(HEURISTICS)
    pairs = list(itertools.combinations_with_replacement(names, 2))
    jobs = [(a, b, n, depth, seed) for a, b in pairs for n in range(games)]
    records = []

    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(mp_context=context) as pool:
        futures = [pool.submit(play_game, job) for job in jobs]
        for future in as_completed(futures):
            if stop is not None and stop.is_set():
                for f in futures:
                    f.cancel()
                return None
            records.append(future.result())
            if progress:
                progress(len(records), len(jobs))

    records.sort(key=lambda r: (names.index(r["a"]), names.index(r["b"]),
                                r["game"]))
    matchups, standings = summarise(records, names, pairs)
    save(records, matchups, standings, "depth%d_games%d" % (depth, games))
    return matchups, standings


def ratio(wins, losses):
    return "%.2f" % (wins / losses) if losses else "no losses"


def summarise(records, names, pairs):
    matchups = []
    total = {n: {"games": 0, "wins": 0, "losses": 0, "draws": 0,
                 "time": 0.0, "moves": 0} for n in names}
    for a, b in pairs:
        games = [r for r in records if r["a"] == a and r["b"] == b]
        a_wins = sum(r["winner"] == 0 for r in games)
        b_wins = sum(r["winner"] == 1 for r in games)
        draws = len(games) - a_wins - b_wins
        first = sum(r["first_player_won"] for r in games)
        matchups.append({"Agent A": a, "Agent B": b, "Games": len(games),
                         "A wins": a_wins, "B wins": b_wins, "Draws": draws,
                         "A win/loss": ratio(a_wins, b_wins),
                         "1st player wins": first})
        for name, index, wins, losses in ((a, 0, a_wins, b_wins),
                                          (b, 1, b_wins, a_wins)):
            t = total[name]
            t["time"] += sum(r["times"][index] for r in games)
            t["moves"] += sum(r["moves"][index] for r in games)
            if a != b:              # mirror matches do not rank a heuristic
                t["games"] += len(games)
                t["wins"] += wins
                t["losses"] += losses
                t["draws"] += draws

    standings = []
    for name in names:
        t = total[name]
        points = (t["wins"] + 0.5 * t["draws"]) / max(t["games"], 1)
        standings.append({
            "Heuristic": name, "Games": t["games"], "Wins": t["wins"],
            "Losses": t["losses"], "Draws": t["draws"],
            "Win/Loss": ratio(t["wins"], t["losses"]),
            "Score %": "%.1f" % (100 * points),
            "Avg ms/move": "%.1f" % (1000 * t["time"] / max(t["moves"], 1))})
    standings.sort(key=lambda row: float(row["Score %"]), reverse=True)
    return matchups, standings


def _write_csv(filename, rows):
    with open(os.path.join(RESULTS_DIR, filename), "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def save(records, matchups, standings, tag):
    os.makedirs(RESULTS_DIR, exist_ok=True)
    _write_csv("matchups_%s.csv" % tag, matchups)
    _write_csv("standings_%s.csv" % tag, standings)
    _write_csv("all_games_%s.csv" % tag, [
        {"Agent A": r["a"], "Agent B": r["b"], "Game": r["game"],
         "First": r["a"] if r["a_first"] else r["b"],
         "Winner": "Draw" if r["winner"] is None
         else "A: " + r["a"] if r["winner"] == 0 else "B: " + r["b"],
         "Moves (columns 1-7)": r["history"]} for r in records])


def print_table(rows):
    widths = {k: max(len(k), *(len(str(r[k])) for r in rows)) for k in rows[0]}
    print("  ".join(k.ljust(widths[k]) for k in widths))
    for r in rows:
        print("  ".join(str(r[k]).ljust(widths[k]) for k in widths))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AI vs AI experiment")
    parser.add_argument("--games", type=int, default=100)
    parser.add_argument("--depth", type=int, default=5)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()

    def show(done, count):
        if done % 50 == 0 or done == count:
            print("  %d / %d games" % (done, count), flush=True)

    matchups, standings = run_experiment(args.games, args.depth, args.seed, show)
    print("\nMATCHUPS")
    print_table(matchups)
    print("\nSTANDINGS (mirror matches excluded)")
    print_table(standings)
    print("\nBest heuristic:", standings[0]["Heuristic"])
    print("CSV files saved in", RESULTS_DIR)
