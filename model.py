from itertools import product

from pgmpy.factors.discrete import TabularCPD
from pgmpy.inference import VariableElimination
from pgmpy.models import DiscreteBayesianNetwork


CONCEPTS = ["Concept1", "Concept2", "Concept3"]
ACTIONS = ["rest", "light", "intensive"]

CONCEPT_GAP = {
    "easy_mastered": 0.00,
    "hard_mastered": 0.00,
    "easy_unmastered": 0.10,
    "hard_unmastered": 0.20,
}

STUDY_GAIN = {"rest": 0.00, "light": 0.13, "intensive": 0.28}
STRESS_CHANGE = {
    "low": {"rest": -0.10, "light": 0.08, "intensive": 0.35},
    "high": {"rest": -0.20, "light": 0.03, "intensive": 0.50},
}

STATES = {concept: list(CONCEPT_GAP) for concept in CONCEPTS}
STATES.update({
    "DaysLeft": ["near", "later"],
    "CurrentStress": ["low", "high"],
    "Action": ACTIONS,
    "ExamSuccess": ["pass", "fail"],
    "FutureStress": ["high", "low"],
})


def pass_probability(concept1, concept2, concept3, days_left, action):
    gap = sum(CONCEPT_GAP[state] for state in (concept1, concept2, concept3))
    deadline_penalty = 0.05 if days_left == "near" else 0.0
    gain = min(gap, STUDY_GAIN[action])
    return 0.92 - gap - deadline_penalty + gain


def high_stress_probability(current_stress, days_left, action):
    baseline = 0.10 if current_stress == "low" else 0.45
    deadline_pressure = 0.10 if days_left == "near" else 0.0
    probability = baseline + STRESS_CHANGE[current_stress][action] + deadline_pressure
    return max(0.02, min(0.98, probability))


def uniform_cpd(variable):
    states = STATES[variable]
    return TabularCPD(
        variable=variable,
        variable_card=len(states),
        values=[[1 / len(states)] for _ in states],
        state_names={variable: states},
    )


def outcome_cpd(variable, parents, probability_function):
    parent_states = [STATES[parent] for parent in parents]
    probabilities = [
        probability_function(*combination)
        for combination in product(*parent_states)
    ]
    return TabularCPD(
        variable=variable,
        variable_card=2,
        values=[probabilities, [1 - p for p in probabilities]],
        evidence=parents,
        evidence_card=[len(states) for states in parent_states],
        state_names={name: STATES[name] for name in [variable, *parents]},
    )


def build_model():
    exam_parents = [*CONCEPTS, "DaysLeft", "Action"]
    stress_parents = ["CurrentStress", "DaysLeft", "Action"]

    edges = [(parent, "ExamSuccess") for parent in exam_parents]
    edges += [(parent, "FutureStress") for parent in stress_parents]
    model = DiscreteBayesianNetwork(edges)

    inputs = [*CONCEPTS, "DaysLeft", "CurrentStress", "Action"]
    model.add_cpds(
        *(uniform_cpd(variable) for variable in inputs),
        outcome_cpd("ExamSuccess", exam_parents, pass_probability),
        outcome_cpd("FutureStress", stress_parents, high_stress_probability),
    )
    model.check_model()
    return model


def evaluate_actions(concept_states, days_left, current_stress, stress_weight=45):
    if len(concept_states) != len(CONCEPTS):
        raise ValueError("Provide exactly three concept states.")
    if days_left < 0:
        raise ValueError("The exam date has already passed.")

    evidence = dict(zip(CONCEPTS, concept_states))
    evidence["DaysLeft"] = "near" if days_left <= 2 else "later"
    evidence["CurrentStress"] = current_stress

    inference = VariableElimination(build_model())
    results = []

    for action in ACTIONS:
        action_evidence = {**evidence, "Action": action}
        outcomes = inference.query(
            variables=["ExamSuccess", "FutureStress"],
            evidence=action_evidence,
            joint=False,
            show_progress=False,
        )
        p_pass = outcomes["ExamSuccess"].get_value(ExamSuccess="pass")
        p_high_stress = outcomes["FutureStress"].get_value(FutureStress="high")
        utility = 100 * p_pass - stress_weight * p_high_stress

        results.append({
            "action": action,
            "p_pass": p_pass,
            "p_high_stress": p_high_stress,
            "utility": utility,
        })

    return results


if __name__ == "__main__":
    results = evaluate_actions(
        concept_states=["hard_unmastered"] * 3,
        days_left=1,
        current_stress="low",
    )

    for result in results:
        print(
            f"{result['action']:>9}  "
            f"pass={result['p_pass']:.0%}  "
            f"high stress={result['p_high_stress']:.0%}  "
            f"expected utility={result['utility']:.2f}"
        )

    best = max(results, key=lambda result: result["utility"])
    print(f"Selected action: {best['action']}")
