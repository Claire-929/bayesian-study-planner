# Bayesian Study Planner

**COSC 329 individual project | Ruoyan Xu**

This Python application takes an exam date, the difficulty and mastery of
three course concepts, and the student's current stress. It uses a Bayesian
network to choose between five hours of intensive study, one hour of light
review, and a rest day. For a study action, the calendar integration finds the
earliest available slot between 13:00 and 21:00 in the selected calendar.

## Setup

Tested with Python 3.12 on macOS.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install --only-binary=cryptography -r requirements.txt
```

## Reproduce the results

```bash
python planner.py
python -m unittest discover -s tests -v
python calendar_api.py --scenario "Intermediate student"
```

`planner.py` evaluates all six scenarios using the simulated date in
`scenarios.json`. It prints the pass probability, high-stress probability,
and expected utility for each action, then checks the selected action.
The third command previews a calendar event without making an API call.

## Plan for your own exams

```bash
cp exams.example.json exams.json
python planner.py --input exams.json
python calendar_api.py --input exams.json
```

Edit your exam dates, current stress (`low` or `high`), and exactly three
concepts per exam. Each concept must use one of `easy_mastered`,
`hard_mastered`, `easy_unmastered`, or `hard_unmastered`. Keep each exam's
`id` stable across edits. The planner uses the Vancouver date by default,
skips expired exams, and chooses the earliest deadline. For exams on the same
date it selects the largest knowledge gap, then the exam ID alphabetically.
To reproduce the example without changing its dates, add
`--study-date 2026-12-13` to either command.

## Run with Google Calendar

Enable Google Calendar API in a Google Cloud project and create a Desktop
OAuth client. If the OAuth app is in testing, add your Google account as a
test user. Save the downloaded file locally as `credentials.json` in the
project directory. Create a demo calendar in Google Calendar and copy its
Calendar ID from the calendar settings.

```bash
export STUDY_CALENDAR_ID='your-demo-calendar-id'
python calendar_api.py --scenario "Intermediate student" --write
python calendar_api.py --scenario "Difficulty test - hard" --write
python calendar_api.py --scenario "Advanced student" --study-date 2026-12-14 --write
```

For your own file, use `python calendar_api.py --input exams.json --write`.
Authorize the app in the browser on the first run. Keep `credentials.json`
and the generated `token.json` local. Re-running the same scenario for the
same date updates its existing event. Personalized runs identify an event by
exam ID and date, so changing the exam's display name does not create a new event. To reproduce the conflict test, add a
busy event from 13:00 to 14:00 on December 13, 2026, to the demo calendar,
then run the intermediate scenario. If the rest of the afternoon is free,
the review starts at 14:00.

## Files

| File | Role |
| --- | --- |
| `model.py` | Defines the eight-node Bayesian network, CPTs, inference, and expected utility |
| `scenarios.json` | Contains six test scenarios and their expected decisions |
| `exams.example.json` | Provides a reproducible example with two exam dates |
| `planner.py` | Computes days until the exam, evaluates scenarios, and checks decisions |
| `calendar_api.py` | Handles OAuth, scans busy intervals, and creates or updates calendar events |
| `tests/` | Covers CPTs, scenarios, input validation, slot selection, and mocked API writes |
| `results/` | Contains scenario output, unit test results, and calendar demonstration evidence |
| `REPORT.md` | Describes the model, experiment, results, and limitations |

## Status and known limitations

All six scenario checks and all 13 automated tests passed. The original live calendar
demo verified event creation, updating, and moving a review around a busy
class. Calendar availability is read from the selected calendar. The planner
schedules one day per run and uses a fixed afternoon scheduling window. A
pgmpy dependency emits a deprecation warning during import on the test setup.