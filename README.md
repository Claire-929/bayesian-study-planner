# Bayesian Study Planner

**COSC 329 Individual Project · Ruoyan Xu**

Bayesian Study Planner recommends a five-hour intensive session, a one-hour
review, or a rest day. It compares exam success and future stress using the
exam date, current stress, and the difficulty and mastery of three concepts.
Try the interactive Streamlit app or reproduce the experiments from the
command line. Google Calendar integration is optional.

## Quick Demo

From the project directory, create a Python 3.12 environment and start the app.
If you already have a project `.venv`, skip the first command.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --only-binary=cryptography -r requirements-web.txt
python -m streamlit run app.py
```

If Streamlit displays an optional email prompt on first launch, press Enter
to leave it blank. Open the **Local URL** shown in the terminal, usually
`http://localhost:8501`. Keep the terminal running while using the page.

1. Leave **Connect Google Calendar** unchecked and select **Difficulty
   comparison — hard**.
2. Set **Current stress** to **Low**. **Intensive study (5 hours)** wins
   with an expected utility of **60.25**.
3. Change only **Current stress** to **High**. **Light review (1 hour)**
   wins with an expected utility of **43.90**.

The table shows the pass probability, high-stress probability, and expected
utility for all three actions. Use **Number of exams** to enter up to five
exams and edit each exam's date and three concept states. The planner chooses
the nearest upcoming exam, then the largest knowledge gap when dates tie.
Exam inputs are kept in the current browser session. See [WEB_DEMO.md](WEB_DEMO.md)
for the calendar walkthrough.

## Reproduce the experiments and run tests

With the web dependencies installed, run these commands from the project root.
They work without Google credentials.

```bash
python planner.py
python evaluate.py
python planner.py --input exams.example.json --study-date 2026-12-13
python -m unittest discover -s tests -v
```

- The first command evaluates six fixed scenarios and prints a PASS or FAIL
  for each expected decision.
- The evaluation command exports a stress-weight sensitivity analysis and all
  256 input profiles to `results/`.
- The example-file command selects **COSC 329 Final** and prints
  `Selected intensive`.
- The full suite runs **17 tests**, including three Streamlit tests and one evaluation test that recomputes all 256 profiles. For a
  command-line-only install, use `requirements.txt` in place of
  `requirements-web.txt`. The three web tests will be skipped.

For a personal command-line plan, copy `exams.example.json` to `exams.json`
and enter your current stress and exam dates. Each exam needs a stable ID and
exactly three concepts. Supported concept states are `easy_mastered`,
`hard_mastered`, `easy_unmastered`, and `hard_unmastered`.

```bash
python planner.py --input exams.json
python calendar_api.py --input exams.json
```

The second command prints an event preview. Add `--study-date YYYY-MM-DD`
to specify the planning date. The default for personal inputs is today's date
in Vancouver.

## Connect Google Calendar

1. Enable the Google Calendar API in a Google Cloud project and create a
   **Desktop app** OAuth client. If the app is in testing, add your Google
   account as a test user.
2. Save the downloaded client file as `credentials.json` in the project
   root. Create a test calendar and copy its Calendar ID from Google Calendar
   settings.
3. In Streamlit, enable **Connect Google Calendar**, enter the test Calendar ID,
   and select **Check availability**. Complete Google sign-in if prompted.
4. Review the proposed event and select **Confirm and save event**. The app
   rechecks availability before saving.

The planner compares feasible actions in utility order. It searches the
selected calendar for a slot between **13:00 and 21:00 Vancouver time**.
The web app excludes elapsed time for today's plan. A rest recommendation
creates an all-day entry marked as free. To update a web plan, keep the same
exam in the same input slot on the same planning date. Web slots and plans
created with command-line exam IDs are tracked separately.

To write a personal plan from the command line:

```bash
export STUDY_CALENDAR_ID='your-demo-calendar-id'
python calendar_api.py --input exams.json --write
```

Keep `credentials.json`, the generated `token.json`, and your personal
`exams.json` on your own machine.

## Model and evidence

The eight-node Bayesian network uses pgmpy's `VariableElimination` to query
the probability of passing and the probability of high future stress for
each action. The expected utility is **100 × P(pass) − 45 × P(high stress)**.
See [REPORT.md](REPORT.md) for the conditional probability tables, comparison
scenarios, and interpretation.

| Location | Purpose |
| --- | --- |
| `app.py` | Interactive inputs, utility comparison, and explicit calendar confirmation |
| `model.py` | Network structure, CPTs, inference, and utility calculation |
| `planner.py` | Scenario evaluation and personal exam selection |
| `evaluate.py` | Reproducible stress-weight sweep and complete discrete input grid |
| `calendar_api.py` | OAuth, availability checks, and calendar event creation or updating |
| `scenarios.json`, `exams.example.json` | Six fixed test scenarios and a multi-exam example |
| `tests/` | Model, scheduling, calendar adapter, and web interface tests |
| `results/` | Scenario output, evaluation CSVs, automated test log, and calendar evidence |

## Feature and verification checklist

| Project requirement | How to demonstrate it | Passing criterion and evidence |
| --- | --- | --- |
| Model three concepts and compute action utility | Run `python planner.py` | All CPT columns sum to 1. Each action has two inferred outcome probabilities and an expected utility. All six decisions match the expected actions in [scenarios.json](scenarios.json). See [scenario output](results/scenario_results.txt). |
| Change exam priority and personalize the plan | Run the sample JSON command or add a second exam in Streamlit | The earlier upcoming exam is selected. Changing only stress switches the hard preset from intensive study to review. Examples are in [exams.example.json](exams.example.json) and [web tests](tests/test_web_demo.py). |
| Avoid calendar conflicts and choose a feasible action | Reproduce the conflict test on a test calendar, or run the unit suite | A one-hour review moves past a busy class. An infeasible five-hour block falls back to a shorter feasible action or rest. See [conflict evidence](results/calendar_conflict_test.txt) and [workflow tests](tests/test_workflow.py). |
| Create or update the calendar plan | Read the live command-line result or follow the web walkthrough | Low stress creates a five-hour event. Changing only current stress to high updates that same event to one hour. See the [live replan log](results/calendar_replan_live.txt). |
| Reproduce the evaluation and test run | Run `python evaluate.py` and the unittest command | The evaluation writes 108 sensitivity action rows and 768 grid action rows. The [test log](results/unit_tests.txt) reports 17 tests and OK when web dependencies are installed. |

## Project status and known limitations

All six scenario checks and all 17 automated tests passed with the web
dependencies installed. The web calendar confirmation test uses a mock
service. The live command-line demo used Google Calendar and updated the
same event from five hours to one hour after changing only current stress.

- The Streamlit demo runs locally. The app plans one action for one exam on
  the selected date and checks availability on the specified calendar.
- Web exam identity follows its input slot, so keep the same exam in that
  slot when updating its calendar plan.
- The web interface excludes elapsed time when planning for today. The
  command-line scheduler searches the entire 13:00–21:00 window on the
  chosen date. Use a future date or the web interface for live scheduling
  if part of today's window has already elapsed.
- Availability checks and Google Calendar writes are separate operations.
  Events added between a check and a write can still introduce a conflict.
- The CPTs are hand-specified assumptions. pgmpy may print an upstream
  deprecation warning during import.
