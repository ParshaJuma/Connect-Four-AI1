"""Tkinter interface: play against the AI, watch AI vs AI, run the experiment."""

import csv
import os
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from ai import MinimaxAI, WIN_SCORE
from board import Board, COLS, EMPTY, ROWS
from experiment import RESULTS_DIR, run_experiment
from heuristics import DESCRIPTIONS, HEURISTICS

CELL = 84
TOP = 90                       # space above the board for the hovering disc
BLUE = "#1f4e9c"
BACK = "#eef1f6"
COLORS = {EMPTY: BACK, 0: "#e03b3b", 1: "#f5c518"}
COLOR_NAMES = ("Red", "Yellow")
HUMAN_FILE = os.path.join(RESULTS_DIR, "human_scores.csv")
NAMES = list(HEURISTICS)

HUMAN_MODE = "Human vs AI"
AI_MODE = "AI vs AI"


class PlayTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=10)
        self.board = Board()
        self.generation = 0            # changes on New Game; drops old results
        self.results = queue.Queue()
        self.busy = self.animating = False
        self.started = False
        self.hover = None

        self.mode = tk.StringVar(value=HUMAN_MODE)
        self.first = tk.StringVar(value="Human")
        self.ai_one = tk.StringVar(value="H4 Strategic")
        self.ai_two = tk.StringVar(value="H1 Positional")
        self.depth = tk.IntVar(value=5)
        self.status = tk.StringVar()
        self.info = tk.StringVar()

        self.canvas = tk.Canvas(self, width=COLS * CELL,
                                height=TOP + ROWS * CELL + 30,
                                bg=BACK, highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="n")
        self.canvas.bind("<Motion>", self.on_motion)
        self.canvas.bind("<Leave>", lambda e: self.set_hover(None))
        self.canvas.bind("<Button-1>", self.on_click)
        self.bind_all("<Key>", self.on_key)

        self._build_panel()
        self.new_game()
        self.after(50, self.poll)

    # ------------------------------------------------------------ layout
    def _build_panel(self):
        panel = ttk.Frame(self, padding=(15, 0))
        panel.grid(row=0, column=1, sticky="nsew")

        def row(r, text, widget):
            ttk.Label(panel, text=text).grid(row=r, column=0, sticky="w", pady=3)
            widget.grid(row=r, column=1, sticky="ew", pady=3)

        def combo(var, values):
            box = ttk.Combobox(panel, textvariable=var, values=values,
                               state="readonly", width=18)
            box.bind("<<ComboboxSelected>>", lambda e: self.new_game())
            return box

        row(0, "Mode", combo(self.mode, [HUMAN_MODE, AI_MODE]))
        self.first_box = combo(self.first, ["Human", "AI"])
        row(1, "Who starts", self.first_box)
        row(2, "AI heuristic", combo(self.ai_one, NAMES))
        self.second_box = combo(self.ai_two, NAMES)
        row(3, "Second AI", self.second_box)
        row(4, "Search depth", ttk.Spinbox(panel, from_=1, to=8, width=5,
                                           textvariable=self.depth,
                                           state="readonly",
                                           command=self.new_game))
        ttk.Button(panel, text="New Game", command=self.new_game).grid(
            row=5, column=0, columnspan=2, sticky="ew", pady=(10, 2))
        self.start_button = ttk.Button(panel, text="Start AI vs AI",
                                       command=self.start_ai_match)
        self.start_button.grid(row=6, column=0, columnspan=2, sticky="ew")

        ttk.Label(panel, textvariable=self.status, wraplength=310,
                  font=("Segoe UI", 13, "bold")).grid(
            row=7, column=0, columnspan=2, sticky="w", pady=(12, 4))
        ttk.Label(panel, textvariable=self.info, wraplength=310,
                  justify="left").grid(row=8, column=0, columnspan=2,
                                       sticky="w")

        ttk.Label(panel, text="Human vs AI score",
                  font=("Segoe UI", 11, "bold")).grid(
            row=9, column=0, columnspan=2, sticky="w", pady=(16, 4))
        columns = ("Heuristic", "You won", "AI won", "Draw")
        self.table = ttk.Treeview(panel, columns=columns, show="headings",
                                  height=4)
        for name in columns:
            self.table.heading(name, text=name)
            self.table.column(name, width=115 if name == "Heuristic" else 65,
                              anchor="center")
        self.table.grid(row=10, column=0, columnspan=2)
        ttk.Button(panel, text="Reset score", command=self.reset_scores).grid(
            row=11, column=0, columnspan=2, sticky="e", pady=4)
        self.refresh_scores()

    # ------------------------------------------------------------- game
    def new_game(self):
        self.generation += 1
        self.board = Board()
        self.busy = self.animating = False
        human = self.mode.get() == HUMAN_MODE
        self.first_box.config(state="readonly" if human else "disabled")
        self.second_box.config(state="disabled" if human else "readonly")
        self.start_button.config(state="disabled" if human else "normal")
        self.started = human

        if human:
            self.human_side = 0 if self.first.get() == "Human" else 1
            self.info.set(DESCRIPTIONS[self.ai_one.get()] +
                          "\n\nClick a column (or press 1-7) to drop a disc.")
        else:
            self.human_side = None
            self.info.set("Red: %s\nYellow: %s" %
                          (self.ai_one.get(), self.ai_two.get()))
        self.draw()
        if human:
            self.next_turn()
        else:
            self.status.set("Press 'Start AI vs AI'")

    def start_ai_match(self):
        self.new_game()
        self.started = True
        self.next_turn()

    def next_turn(self):
        if self.board.is_over():
            return self.finish()
        side = self.board.turn
        if side == self.human_side:
            self.status.set("Your turn (%s)" % COLOR_NAMES[side])
            return
        if self.human_side is not None or side == 0:
            name = self.ai_one.get()
        else:
            name = self.ai_two.get()
        self.status.set("%s (%s) is thinking..." % (name, COLOR_NAMES[side]))
        self.busy = True
        ai = MinimaxAI(name, self.depth.get())
        threading.Thread(target=self.think, daemon=True,
                         args=(ai, self.board.copy(), self.generation)).start()

    def think(self, ai, board, generation):
        """Runs in a background thread so the window stays responsive."""
        col = ai.choose_move(board, exact_scores=True)
        self.results.put((generation, col, ai))

    def poll(self):
        try:
            while True:
                generation, col, ai = self.results.get_nowait()
                if generation == self.generation:
                    self.show_thinking(ai, col)
                    self.drop(col)
        except queue.Empty:
            pass
        self.after(50, self.poll)

    def show_thinking(self, ai, col):
        def text(score):
            if score >= WIN_SCORE:
                return "WIN"
            if score <= -WIN_SCORE:
                return "LOSS"
            return str(score)

        scores = "   ".join("%d: %s" % (c + 1, text(ai.last_scores[c]))
                            for c in sorted(ai.last_scores))
        self.info.set("%s chose column %d\nDepth %d | %d nodes | %.2f s\n"
                      "Column scores:\n%s" %
                      (ai.name, col + 1, ai.depth, ai.nodes, ai.last_time,
                       scores))

    def drop(self, col):
        """Animate a disc falling, then make the move."""
        self.busy = self.animating = True
        generation = self.generation
        color = COLORS[self.board.turn]
        target = TOP + (ROWS - 1 - self.board.heights[col]) * CELL + CELL // 2
        x = col * CELL + CELL // 2
        self.draw()
        disc = self.circle(x, TOP // 2, color)

        def fall(y):
            if generation != self.generation:
                return
            if y < target:
                self.canvas.coords(disc, *self.bounds(x, y))
                self.after(12, fall, y + 28)
                return
            self.board.play(col)
            self.busy = self.animating = False
            self.draw()
            if self.human_side is None:      # pause so people can follow
                self.busy = True
                self.after(500, resume)
            else:
                self.next_turn()

        def resume():
            if generation == self.generation:
                self.busy = False
                self.next_turn()

        fall(TOP // 2)

    def finish(self):
        winner = self.board.winner()
        if self.human_side is None:
            names = (self.ai_one.get(), self.ai_two.get())
            self.status.set("Draw!" if winner is None else "%s (%s) wins!" %
                            (names[winner], COLOR_NAMES[winner]))
        else:
            if winner is None:
                result, message = "Draw", "Draw!"
            elif winner == self.human_side:
                result, message = "Human", "You win!"
            else:
                result, message = "AI", "AI wins!"
            self.status.set(message + "  Press New Game.")
            self.record(result)
        self.draw()

    # ----------------------------------------------------------- scores
    def record(self, result):
        os.makedirs(RESULTS_DIR, exist_ok=True)
        new_file = not os.path.exists(HUMAN_FILE)
        with open(HUMAN_FILE, "a", newline="") as f:
            writer = csv.writer(f)
            if new_file:
                writer.writerow(["heuristic", "depth", "first", "winner",
                                 "moves"])
            writer.writerow([self.ai_one.get(), self.depth.get(),
                             "Human" if self.human_side == 0 else "AI", result,
                             "".join(str(c + 1) for c in self.board.history)])
        self.refresh_scores()

    def refresh_scores(self):
        count = {n: {"Human": 0, "AI": 0, "Draw": 0} for n in NAMES}
        if os.path.exists(HUMAN_FILE):
            with open(HUMAN_FILE, newline="") as f:
                for row in csv.DictReader(f):
                    count[row["heuristic"]][row["winner"]] += 1
        self.table.delete(*self.table.get_children())
        for n in NAMES:
            self.table.insert("", "end", values=(
                n, count[n]["Human"], count[n]["AI"], count[n]["Draw"]))

    def reset_scores(self):
        if messagebox.askyesno("Reset", "Delete all Human vs AI scores?"):
            if os.path.exists(HUMAN_FILE):
                os.remove(HUMAN_FILE)
            self.refresh_scores()

    # ----------------------------------------------------- input, drawing
    def can_click(self):
        return (self.human_side is not None and not self.busy
                and not self.board.is_over()
                and self.board.turn == self.human_side)

    def on_click(self, event):
        col = event.x // CELL
        if self.can_click() and col in self.board.valid_moves():
            self.drop(col)

    def on_key(self, event):
        if not self.winfo_viewable() or event.char not in tuple("1234567"):
            return
        col = int(event.char) - 1
        if self.can_click() and col in self.board.valid_moves():
            self.drop(col)

    def on_motion(self, event):
        self.set_hover(min(event.x // CELL, COLS - 1))

    def set_hover(self, col):
        if col != self.hover:
            self.hover = col
            if not self.animating:     # do not erase a falling disc
                self.draw()

    @staticmethod
    def bounds(x, y):
        r = CELL // 2 - 8
        return x - r, y - r, x + r, y + r

    def circle(self, x, y, color, outline="", width=1):
        return self.canvas.create_oval(*self.bounds(x, y), fill=color,
                                       outline=outline, width=width)

    def draw(self):
        c = self.canvas
        c.delete("all")
        c.create_rectangle(0, TOP, COLS * CELL, TOP + ROWS * CELL,
                           fill=BLUE, outline="")
        winning = self.board.winning_cells()
        for col in range(COLS):
            x = col * CELL + CELL // 2
            for row in range(ROWS):
                y = TOP + (ROWS - 1 - row) * CELL + CELL // 2
                won = (col, row) in winning
                self.circle(x, y, COLORS[self.board.cell(col, row)],
                            "#19d14b" if won else "", 6 if won else 1)
            c.create_text(x, TOP + ROWS * CELL + 15, text=str(col + 1),
                          font=("Segoe UI", 12, "bold"))
        if (self.hover is not None and self.can_click()
                and self.hover in self.board.valid_moves()):
            self.circle(self.hover * CELL + CELL // 2, TOP // 2,
                        COLORS[self.board.turn])


class ExperimentTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=10)
        self.games = tk.IntVar(value=100)
        self.depth = tk.IntVar(value=5)
        self.status = tk.StringVar(value="Press Run to start the experiment.")
        self.messages = queue.Queue()
        self.stop = threading.Event()
        self.worker = None

        bar = ttk.Frame(self)
        bar.pack(fill="x")
        ttk.Label(bar, text="Games per matchup").pack(side="left")
        ttk.Spinbox(bar, from_=2, to=500, increment=2, width=6,
                    textvariable=self.games).pack(side="left", padx=(5, 15))
        ttk.Label(bar, text="Depth").pack(side="left")
        ttk.Spinbox(bar, from_=1, to=7, width=4,
                    textvariable=self.depth).pack(side="left", padx=5)
        self.run_button = ttk.Button(bar, text="Run", command=self.run)
        self.run_button.pack(side="left", padx=5)
        ttk.Button(bar, text="Stop", command=self.stop.set).pack(side="left")

        self.progress = ttk.Progressbar(self)
        self.progress.pack(fill="x", pady=8)
        ttk.Label(self, textvariable=self.status,
                  font=("Segoe UI", 11, "bold")).pack(anchor="w")

        ttk.Label(self, text="Standings (mirror matches excluded)").pack(
            anchor="w", pady=(10, 2))
        self.standings = self._table(4)
        ttk.Label(self, text="Matchups").pack(anchor="w", pady=(10, 2))
        self.matchups = self._table(10)
        self.load_saved()

    def _table(self, height):
        table = ttk.Treeview(self, show="headings", height=height)
        table.pack(fill="x")
        return table

    @staticmethod
    def fill(table, rows):
        table.delete(*table.get_children())
        columns = list(rows[0])
        table.config(columns=columns)
        for name in columns:
            table.heading(name, text=name)
            wide = name in ("Heuristic", "Agent A", "Agent B")
            table.column(name, width=110 if wide else 90, minwidth=50,
                         anchor="center")
        table.config(displaycolumns="#all")   # recompute the table width
        for row in rows:
            table.insert("", "end", values=[row[n] for n in columns])

    def load_saved(self):
        """Show the last full run (100 games, depth 5) if it exists."""
        tables = []
        for kind in ("standings", "matchups"):
            path = os.path.join(RESULTS_DIR, kind + "_depth5_games100.csv")
            if not os.path.exists(path):
                return
            with open(path, newline="") as f:
                tables.append(list(csv.DictReader(f)))
        self.fill(self.standings, tables[0])
        self.fill(self.matchups, tables[1])
        self.status.set("Saved result (100 games, depth 5). Best heuristic: "
                        + tables[0][0]["Heuristic"])

    def run(self):
        if self.worker and self.worker.is_alive():
            return
        try:
            games, depth = self.games.get(), self.depth.get()
            if games < 1 or not 1 <= depth <= 7:
                raise ValueError
        except (tk.TclError, ValueError):
            messagebox.showerror("Input", "Enter valid games and depth (1-7).")
            return
        self.stop.clear()
        self.progress["value"] = 0
        self.run_button.config(state="disabled")
        self.status.set("Starting...")
        self.worker = threading.Thread(target=self.work, args=(games, depth),
                                       daemon=True)
        self.worker.start()
        self.after(100, self.poll)

    def work(self, games, depth):
        try:
            result = run_experiment(
                games, depth, stop=self.stop,
                progress=lambda d, n: self.messages.put(("progress", (d, n))))
            self.messages.put(("done", result))
        except Exception as error:          # show problems in the window
            self.messages.put(("error", error))

    def poll(self):
        while not self.messages.empty():
            kind, data = self.messages.get()
            if kind == "progress":
                self.progress.config(maximum=data[1], value=data[0])
                self.status.set("Played %d of %d games" % data)
                continue
            self.run_button.config(state="normal")
            if kind == "error":
                self.status.set("Error: %s" % data)
            elif data is None:
                self.status.set("Stopped.")
            else:
                matchups, standings = data
                self.fill(self.standings, standings)
                self.fill(self.matchups, matchups)
                self.status.set("Finished. Best heuristic: %s. CSV files are "
                                "in the results folder." %
                                standings[0]["Heuristic"])
            return
        self.after(100, self.poll)


def start():
    root = tk.Tk()
    root.title("Connect Four - Minimax with Alpha-Beta (CSE 4383)")
    root.configure(bg=BACK)
    tabs = ttk.Notebook(root)
    tabs.pack(fill="both", expand=True)
    play = PlayTab(tabs)
    experiment = ExperimentTab(tabs)
    tabs.add(play, text="  Play  ")
    tabs.add(experiment, text="  Experiment (AI vs AI)  ")

    def close():
        experiment.stop.set()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close)
    root.mainloop()
