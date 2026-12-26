# Connect Four: Adversarial Search (CSE 4383 Assignment)

## Run
    python main.py

Needs Python 3.8+ with Tkinter (included in the python.org Windows installer).
No other packages. On Ubuntu: `sudo apt install python3-tk`.

## Files
| File | Content |
|---|---|
| main.py | Starts the interface |
| gui.py | Play tab (Human vs AI, AI vs AI) and Experiment tab |
| board.py | Game rules (bitboard) |
| heuristics.py | H1 Positional, H2 Offensive, H3 Defensive, H4 Strategic |
| ai.py | Minimax with alpha-beta pruning |
| experiment.py | 100 games per matchup, win/loss ratio, CSV output |
| results/ | Experiment results and Human vs AI scores |

## Experiment from the terminal
    python experiment.py --games 100 --depth 5

## Method
- 4 heuristics give 10 matchups (including mirror matches), 100 games each.
- Each game starts with 4 random moves, because minimax is deterministic.
  Each opening is played twice with the agents swapping sides.
- Same seed gives the same games; move times depend on the computer.
