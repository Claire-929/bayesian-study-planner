"""Export reproducible scenario sensitivity and Bayesian input-grid results."""

import csv
import json
from collections import Counter
from datetime import date
from itertools import product
from pathlib import Path

from model import CONCEPT_GAP, evaluate_actions
from planner import SCENARIOS_FILE


OUTPUT = Path(__file__).with_name("results")
STRESS_WEIGHTS = (0, 25, 45, 60, 75, 100)


def best_action(rows):
    return max(rows, key=lambda row: row["utility"])["action"]


def sensitivity_rows():
    data = json.loads(SCENARIOS_FILE.read_text(encoding="utf-8"))
    study_day = date.fromisoformat(data["as_of"])
    for scenario in data["scenarios"]:
        days = (date.fromisoformat(scenario["exam_date"]) - study_day).days
        states = list(scenario["concepts"].values())
        for weight in STRESS_WEIGHTS:
            rows = evaluate_actions(states, days, scenario["current_stress"], weight)
            winner = best_action(rows)
            for row in rows:
                yield {
                    "scenario": scenario["name"],
                    "stress_weight": weight,
                    "action": row["action"],
                    "p_pass": round(row["p_pass"], 4),
                    "p_high_stress": round(row["p_high_stress"], 4),
                    "expected_utility": round(row["utility"], 4),
                    "recommended_action": winner,
                }


def grid_rows():
    for states in product(CONCEPT_GAP, repeat=3):
        for days, stress in product((1, 4), ("low", "high")):
            rows = evaluate_actions(states, days, stress)
            winner = best_action(rows)
            for row in rows:
                yield {
                    "concept_1": states[0],
                    "concept_2": states[1],
                    "concept_3": states[2],
                    "days_remaining": days,
                    "current_stress": stress,
                    "action": row["action"],
                    "p_pass": round(row["p_pass"], 4),
                    "p_high_stress": round(row["p_high_stress"], 4),
                    "expected_utility": round(row["utility"], 4),
                    "recommended_action": winner,
                }


def write_csv(filename, rows):
    with (OUTPUT / filename).open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    OUTPUT.mkdir(exist_ok=True)
    sensitivity = list(sensitivity_rows())
    grid = list(grid_rows())
    write_csv("stress_sensitivity.csv", sensitivity)
    write_csv("scenario_grid.csv", grid)
    winners = Counter(row["action"] for row in grid if row["action"] == row["recommended_action"])
    print(f"Sensitivity: {len(sensitivity)} action rows")
    print(f"Input grid: {sum(winners.values())} profiles; {len(grid)} action rows")
    for action in ("rest", "light", "intensive"):
        print(f"{action}: {winners[action]}")


if __name__ == "__main__":
    main()
