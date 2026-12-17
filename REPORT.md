# Bayesian Study Planner

**COSC 329 Individual Project | Ruoyan Xu**

## Objective

I built a study planner that uses a Bayesian network to choose a daily study action based on the exam date, the difficulty and mastery of three course concepts, and the student's current stress. It compares a five-hour intensive study session, a one-hour review, and a rest day. The planner uses Google Calendar to find an available time and to create or update the selected plan.

## Bayesian Network

The network has eight variables. I used Bayesian inference, conditional probability tables, and expected utility as the three course concepts in the demonstration scenarios.

| Variable | States | Role |
| --- | --- | --- |
| `Concept1` | Easy and mastered, hard and mastered, easy and unmastered, hard and unmastered | Evidence about the first concept |
| `Concept2` | Same four states | Evidence about the second concept |
| `Concept3` | Same four states | Evidence about the third concept |
| `DaysLeft` | Near (0–2 days), later (3 or more days) | Evidence derived from the exam date |
| `CurrentStress` | Low, high | Evidence supplied by the student |
| `Action` | Rest, light review, intensive study | Candidate action evaluated by the planner |
| `ExamSuccess` | Pass, fail | Outcome queried by the planner |
| `FutureStress` | High, low | Outcome queried by the planner |

`ExamSuccess` depends on `Concept1`, `Concept2`, `Concept3`, `DaysLeft`, and `Action`. `FutureStress` depends on `CurrentStress`, `DaysLeft`, and `Action`. The input nodes have uniform priors because their states are supplied as evidence during each action evaluation.

In personalized mode, a JSON file provides the student's current stress and a list of exams with dates and concept states. The planner skips past exams and selects the nearest upcoming exam. If two exams have the same date, it selects the one with the larger knowledge gap, then uses the exam ID to break a remaining tie. The Bayesian decision step evaluates actions for that exam on the selected planning date.

## Conditional Probability Tables

I hand-specified the parameters and generated the CPT columns by enumerating all parent-state combinations. I used synthetic profiles for evaluation. The project involved no model training or fitting to student data.

### Exam success

Each mastered concept contributes 0.00 to the knowledge gap. An easy unmastered concept contributes 0.10, and a hard unmastered concept contributes 0.20. The three contributions are added together.

The baseline pass probability is 0.92. I subtract the knowledge gap and an additional 0.05 when the exam is near. The gains for rest, light review, and intensive study are 0.00, 0.13, and 0.28, respectively. The gain is capped at the remaining knowledge gap so that studying gives little or no additional benefit when the concepts are already mastered.

For example, the hard difficulty scenario has one hard unmastered concept, one easy unmastered concept, and one mastered concept. The knowledge gap is 0.30, and the exam is near. This gives the following CPT entries.

| Action | P(Pass) | P(Fail) |
| --- | ---: | ---: |
| Rest | 0.57 | 0.43 |
| Light review | 0.70 | 0.30 |
| Intensive study | 0.85 | 0.15 |

### Future stress

The baseline probability of high future stress is 0.10 when current stress is low and 0.45 when current stress is high. A near exam adds 0.10. The action adjustment depends on the student's current stress.

| Current stress | Rest adjustment | Light review adjustment | Intensive study adjustment |
| --- | ---: | ---: | ---: |
| Low | −0.10 | +0.08 | +0.35 |
| High | −0.20 | +0.03 | +0.50 |

I bounded the resulting probability between 0.02 and 0.98. The table below shows P(`FutureStress = high`). The probability of low future stress is one minus the corresponding entry.

| Current stress | Days left | Rest | Light review | Intensive study |
| --- | --- | ---: | ---: | ---: |
| Low | Near | 0.10 | 0.28 | 0.55 |
| Low | Later | 0.02 | 0.18 | 0.45 |
| High | Near | 0.35 | 0.58 | 0.98 |
| High | Later | 0.25 | 0.48 | 0.95 |

## Inference and Decision Rule

I used pgmpy's built-in `VariableElimination` algorithm. For each candidate action, I set the three concept states, the days-left category, current stress, and that action as evidence. The inference queries are the marginal probabilities P(`ExamSuccess = pass` | evidence) and P(`FutureStress = high` | evidence).

For each action, I calculate:

**Expected utility = 100 × P(pass | evidence) − 45 × P(high future stress | evidence)**

Passing is worth 100 utility points, and high future stress costs 45 points. The planner ranks the actions by expected utility. In the hard, low-stress scenario, the intensive session has an expected utility of `100 × 0.85 − 45 × 0.55 = 60.25`.

When writing to Google Calendar, the planner checks the selected calendar for busy events and looks for a continuous free slot between 13:00 and 21:00 in the Vancouver time zone. If a study action does not fit, the planner tries the next action in utility order. Rest creates an all-day entry marked as free and preserves existing events. The exam ID and planning date identify a personalized plan so that rerunning it can update the same event.

## Evaluation Setup

I ran six reproducible scenarios using December 13, 2026 as the simulated planning date. The struggling, intermediate, and advanced scenarios represent students with different levels of preparation. The difficulty comparison changes only the difficulty of Bayesian inference. The stress comparison reuses the hard scenario and changes only the student's current stress.

I checked that each scenario produced its expected decision and used the action-level probabilities and utility values to explain the results. The complete output is in `results/scenario_results.txt`.

## Results

Each action column shows expected utility.

| Scenario | Rest | Light review | Intensive study | Selected action |
| --- | ---: | ---: | ---: | --- |
| Struggling student | 22.50 | 27.40 | 30.25 | Intensive study |
| Intermediate student | 62.50 | 67.40 | 62.25 | Light review |
| Advanced student | 91.10 | 83.90 | 71.75 | Rest |
| Difficulty test, easy | 62.50 | 67.40 | 62.25 | Light review |
| Difficulty test, hard | 52.50 | 57.40 | 60.25 | Intensive study |
| Same hard scenario, high stress | 41.25 | 43.90 | 40.90 | Light review |

## Discussion

The struggling student's predicted pass probability rose from 27% with rest to 55% with intensive study. The improvement was large enough for the intensive session to have the highest utility despite its 55% predicted chance of high future stress.

For the intermediate student, the pass probability rose from 80% with light review to 87% with intensive study. The probability of high future stress also increased from 28% to 55%. The extra study therefore lowered expected utility by 5.15 points. For the advanced student, predicted pass probability stayed at 92% across all three actions. Rest had the lowest stress probability and the highest expected utility.

In the difficulty comparison, changing Bayesian inference from easy to hard increased the total knowledge gap from 0.20 to 0.30. The recommendation switched from light review to intensive study while mastery, exam timing, and current stress stayed fixed. In the hard scenario, intensive study improved the pass probability by 15 percentage points over light review. That benefit outweighed the 27-point increase in high-stress probability at the chosen utility weights.

Changing only current stress from low to high left the pass probabilities unchanged. Under high current stress, the probability of high future stress was 58% for light review and 98% for intensive study. The 40-point difference outweighed the intensive session's extra pass benefit, so the recommendation switched back to light review.

## Sensitivity and Input Coverage

I evaluated all six fixed scenarios at stress penalty weights of 0, 25, 45,
60, 75, and 100. I held each scenario's inputs and conditional probabilities
fixed and changed only the utility weight. For the hard scenario under low
current stress, the recommended action changes as follows.

| Stress penalty weight | Rest utility | Light review utility | Intensive study utility | Selected action |
| ---: | ---: | ---: | ---: | --- |
| 45 | 52.50 | 57.40 | 60.25 | Intensive study |
| 60 | 51.00 | 53.20 | 52.00 | Light review |
| 75 | 49.50 | 49.00 | 43.75 | Rest |

Intensive study and light review tie at a stress penalty of about 55.56.
Light review and rest tie at about 72.22. These thresholds apply to this
scenario's probability estimates. The planner's default penalty remains 45.

I also evaluated all 256 combinations of four states for each of three
concepts, near and later exam dates (represented by 1 and 4 days remaining),
and low and high current stress. At the default weight, the model selected
rest in 56 profiles, light review in 148, and intensive study in 52. In 76 of the
128 matched pairs, changing only current stress changed the recommendation.
These counts describe the model's behavior over equally enumerated inputs
before applying calendar availability. They do not estimate student outcomes
or the distribution of students in a real course.

The full outputs are in
[stress_sensitivity.csv](results/stress_sensitivity.csv) and
[scenario_grid.csv](results/scenario_grid.csv).

## Verification

### Automated Tests

All **17 automated tests passed**, including a test that runs all six decision scenarios. The tests cover CPT normalization, input validation, exam-date boundaries, the stress-only comparison, busy intervals, and fallback from an infeasible intensive session to light review or rest. Mocked Google Calendar tests verify that the first write inserts an event, replanning updates the same event, and the planner excludes its own previous entry when looking for a free time. The three Streamlit tests also cover switching stress levels, prioritizing an earlier exam, and checking calendar availability before a confirmed write. The web calendar test uses a mock service. The evaluation test recomputes all 256 profiles, checks that each has three unique actions and valid probabilities, verifies the utility calculation within the rounding tolerance, and checks that the recommended action has maximum utility.

### Live Google Calendar Tests

In the initial calendar demonstration, a busy class occupied 13:00–14:00. The planner moved the one-hour review to 14:00–15:00 while preserving the class. The hard difficulty scenario then created a five-hour session from 15:00 to 20:00. The advanced scenario created an all-day rest entry.

I also tested the revised planner's personalized input mode with a **December 15, 2026** plan date and a **December 16, 2026** COSC 329 final. I changed only current stress between the two runs.

| Run | Current stress | Selected action | Vancouver time | Calendar result |
| --- | --- | --- | --- | --- |
| First | Low | Intensive study | 13:00–18:00 | Created event |
| Second | High | Light review | 13:00–14:00 | Updated event |

Both runs returned the same Google Calendar event link. This confirmed that changing stress led the program to update the original event. The [live replan log](results/calendar_replan_live.txt) records the two outputs with the private event link removed.

### Reproduction

Follow `README.md` to install the dependencies and optionally configure Google Calendar. The six fixed scenarios, sensitivity and input-grid evaluations, personalized preview, and automated tests run without Google credentials. Install the web dependencies to run all 17 tests.

```bash
python planner.py
python evaluate.py
python planner.py --input exams.example.json --study-date 2026-12-13
python -m unittest discover -s tests -v
```

## Limitations and Future Work

The CPT parameters are hand-specified teaching assumptions. The output probabilities would need to be calibrated against actual quiz, study, and exam data before being used as personal forecasts. The model uses three equally weighted concepts and coarse categories for stress, mastery, and time to the exam. It selects one exam and one action per planning date and reads availability from one calendar.

Future work could update mastery estimates from quiz performance after study sessions, let students adjust the utility weight for stress, and compare the current one-day policy against a multi-day schedule. One experiment would hold exam dates and available time constant across student profiles, then compare predicted utility and missed study sessions for the two scheduling policies.