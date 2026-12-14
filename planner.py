import argparse
import json
import re
from datetime import date, datetime
from pathlib import Path

from zoneinfo import ZoneInfo

from model import CONCEPT_GAP, evaluate_actions


TIME_ZONE = "America/Vancouver"
SCENARIOS_FILE = Path(__file__).with_name("scenarios.json")


def plan_scenario(scenario, as_of):
    exam_date = date.fromisoformat(scenario["exam_date"])
    days_left = (exam_date - as_of).days

    results = evaluate_actions(
        concept_states=list(scenario["concepts"].values()),
        days_left=days_left,
        current_stress=scenario["current_stress"],
    )
    best = max(results, key=lambda result: result["utility"])
    return days_left, results, best["action"]


def select_exam(input_file, as_of):
    data = json.loads(input_file.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("The input must be a JSON object.")
    stress = data.get("current_stress")
    if stress not in ("low", "high"):
        raise ValueError("current_stress must be low or high.")
    exams = data.get("exams")
    if not isinstance(exams, list) or not exams:
        raise ValueError("Provide a non-empty exams list.")

    ids = set()
    upcoming = []
    for exam in exams:
        if not isinstance(exam, dict):
            raise ValueError("Each exam must be a JSON object.")
        exam_id = exam.get("id")
        if not isinstance(exam_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", exam_id):
            raise ValueError("Each exam needs an id of up to 64 letters, digits, underscores, or hyphens.")
        if exam_id in ids:
            raise ValueError(f"Duplicate exam id: {exam_id}")
        ids.add(exam_id)
        name = exam.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"{exam_id}: enter an exam name.")
        exam_date = date.fromisoformat(exam.get("exam_date", ""))
        concepts = exam.get("concepts")
        if not isinstance(concepts, dict) or len(concepts) != 3:
            raise ValueError(f"{exam_id}: provide exactly three named concepts.")
        if any(not name.strip() or not isinstance(state, str) or state not in CONCEPT_GAP
               for name, state in concepts.items()):
            raise ValueError(f"{exam_id}: use named concepts with valid difficulty/mastery states.")
        if exam_date >= as_of:
            gap = sum(CONCEPT_GAP[state] for state in concepts.values())
            priority = (exam_date, -gap, exam_id)
            upcoming.append((priority, {**exam, "current_stress": stress}))

    if not upcoming:
        raise ValueError("No upcoming exams on or after the plan date.")
    return min(upcoming, key=lambda entry: entry[0])[1]


def print_actions(scenario, days_left, results):
    print(f"\n{scenario['name']} | Exam in {days_left} day(s)")
    for result in results:
        print(
            f"  {result['action']:>9}  "
            f"pass={result['p_pass']:.0%}  "
            f"high stress={result['p_high_stress']:.0%}  "
            f"utility={result['utility']:.2f}"
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path)
    parser.add_argument("--study-date", type=date.fromisoformat)
    args = parser.parse_args()
    if args.input:
        as_of = args.study_date or datetime.now(ZoneInfo(TIME_ZONE)).date()
        try:
            scenario = select_exam(args.input, as_of)
        except (OSError, TypeError, ValueError) as error:
            parser.error(str(error))
        days_left, results, selected = plan_scenario(scenario, as_of)
        print_actions(scenario, days_left, results)
        print(f"Selected {selected}")
        return

    data = json.loads(SCENARIOS_FILE.read_text(encoding="utf-8"))
    as_of = date.fromisoformat(data["as_of"])
    failures = []
    for scenario in data["scenarios"]:
        days_left, results, selected = plan_scenario(scenario, as_of)
        print_actions(scenario, days_left, results)
        expected = scenario["expected_action"]
        status = "PASS" if selected == expected else "FAIL"
        print(f"  Selected {selected} | Expected {expected} | {status}")
        if selected != expected:
            failures.append(scenario["name"])

    if failures:
        raise SystemExit(f"Scenario checks failed: {', '.join(failures)}")


if __name__ == "__main__":
    main()
