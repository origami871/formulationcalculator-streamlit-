"""The machine-learning model: it predicts the measured texture of an oil-in-water cream from its recipe.

It learned from the 19 creams in Safta et al. 2023, Plants 12(2):248, https://doi.org/10.3390/plants12020248
(recipes from their Table 11, texture readings from their Table 4, reused under CC BY 4.0).

The app calls trained(), read_formula() and web_data(). To repeat every test on the Machine learning page, run
    python formulator/texture_model.py
It prints the results and rewrites the two results files in the data folder.
"""

from functools import lru_cache
from pathlib import Path

import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import LeaveOneGroupOut, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

DATA = Path(__file__).parent.parent / "data"
CREAMS_FILE = DATA / "published-cream-texture-19-recipes.csv"
MODELS_FILE = DATA / "results-model-comparison.csv"
CREAM_TESTS_FILE = DATA / "results-measured-vs-predicted.csv"

# What goes in: the four amounts the paper changed, in % of the cream -> (name, id in ingredients.csv).
# The oil phase is the total of every oil, butter and fatty alcohol. Emulsifiers are not counted in it.
INPUTS = {
    "emulgade_sucro_pct": ("Emulgade Sucro", "sucro"),
    "cetearyl_glucoside_pct": ("Cetearyl glucoside", "glucoside"),
    "sepigel_305_pct": ("Sepigel 305", "sepigel"),
    "oil_phase_pct": ("Oil phase", None),
}
# What comes out and is good enough to show in the app -> (name, unit).
OUTPUTS = {
    "firmness_g": ("Firmness", "g"),
    "consistency_mJ": ("Consistency", "mJ"),
    "adhesiveness_mJ": ("Adhesiveness", "mJ"),
    "stringiness_mJ": ("Stringiness", "mJ"),
}
# Also measured in the paper, but recipes do not predict them well, so the app only reports the test.
WEAK_OUTPUTS = {"spreadability_force_g": ("Spreadability force", "g"), "viscosity_cP": ("Viscosity", "cP")}

# The authors made one more cream after the 19 (their Table 6). The model never trains on it, so it is a fair test.
EXTRA_CREAM = {
    "emulgade_sucro_pct": 2.566,
    "cetearyl_glucoside_pct": 0.066,
    "sepigel_305_pct": 0.253,
    "oil_phase_pct": 20.67,
}
EXTRA_MEASURED = {"firmness_g": 515.3, "consistency_mJ": 42.6, "adhesiveness_mJ": 24.55}

# Ingredients in ingredients.csv that the 19 creams also contained. Any other oil, emulsifier or thickener is new to the model.
IN_THE_PAPER = {
    "aqua",
    "glycerin",
    "coco",
    "cct",
    "almond",
    "cetearyl",
    "cetstear",
    "glucoside",
    "sucro",
    "sepigel",
    "pheno",
}
SMALL_ADDITIONS = {"Preservative", "Antioxidant", "pH adjuster"}  # used at such low levels that they are not flagged


# ---------------------------------------------------------------- training and testing
def load_data():
    return pd.read_csv(CREAMS_FILE)


def make_models():
    """The three things to compare. "Average" is the score to beat."""
    return {
        "Average": DummyRegressor(),
        "Linear regression": make_pipeline(StandardScaler(), LinearRegression()),
        "Random forest": RandomForestRegressor(n_estimators=300, random_state=0),
    }


def predict_unseen(model, data, output):
    """Predict every cream with a model that never saw its recipe (repeats of a recipe are hidden together)."""
    recipe_name = data[list(INPUTS)].astype(str).agg("/".join, axis=1)
    return cross_val_predict(model, data[list(INPUTS)], data[output], groups=recipe_name, cv=LeaveOneGroupOut())


def test_models(data):
    """Two tables: how well each model did overall, and what it predicted for each cream."""
    overall, creams = [], []
    for output in [*OUTPUTS, *WEAK_OUTPUTS]:
        measured = data[output]
        for name, model in make_models().items():
            unseen = predict_unseen(model, data, output)
            seen = model.fit(data[list(INPUTS)], measured).predict(data[list(INPUTS)])
            overall.append(
                {
                    "output": output,
                    "model": name,
                    "R2_on_creams_it_trained_on": round(r2_score(measured, seen), 2),
                    "R2_on_unseen_recipes": round(r2_score(measured, unseen), 2),
                    "average_miss": round(mean_absolute_error(measured, unseen), 2),
                    "average_miss_percent": round(100 * ((measured - unseen).abs() / measured).mean(), 1),
                }
            )
            if name != "Average" and output in OUTPUTS:
                creams += [
                    {
                        "formula": f,
                        "output": output,
                        "model": name,
                        "measured": m,
                        "predicted_unseen": round(u, 2),
                        "predicted_after_training_on_it": round(s, 2),
                    }
                    for f, m, u, s in zip(data["formula"], measured, unseen, seen)
                ]
    return pd.DataFrame(overall), pd.DataFrame(creams)


# ---------------------------------------------------------------- the model the app uses
@lru_cache
def trained():
    """The linear model of each output, written out as a plain equation: start + effect x amount + effect x amount ...

    miss is its average error on recipes it never saw. low and high are the softest and firmest ends of the scale:
    the lowest and highest value among the 19 creams and the model's own answers inside the tested range."""
    data, equations = load_data(), {}
    amounts = data[list(INPUTS)]
    for output in OUTPUTS:
        model = make_models()["Linear regression"]
        miss = mean_absolute_error(data[output], predict_unseen(model, data, output))
        scaler, line = model.fit(amounts, data[output])
        effects = line.coef_ / scaler.scale_  # back to "per 1 % of the ingredient"
        start = line.intercept_ - (effects * scaler.mean_).sum()
        ends = [
            start
            + sum(
                max(e * a, e * b) if top else min(e * a, e * b)
                for e, a, b in zip(effects, amounts.min(), amounts.max())
            )
            for top in (False, True)
        ]
        equations[output] = {
            "start": start,
            "effects": dict(zip(INPUTS, effects)),
            "miss": miss,
            "low": min(data[output].min(), ends[0]),
            "high": max(data[output].max(), ends[1]),
        }
    return equations


def tested_range():
    """The lowest and highest amount the paper tested, for each input."""
    data = load_data()
    return {key: (float(data[key].min()), float(data[key].max())) for key in INPUTS}


def outside_range(recipe):
    """The amounts that the paper did not test, in words. The model must not be trusted there."""
    problems = []
    for key, (low, high) in tested_range().items():
        if not low <= round(recipe[key], 2) <= high:
            problems.append(f"{INPUTS[key][0]} is {recipe[key]:g}%, and the paper tested {low:g}–{high:g}%")
    return problems


def predict(recipe):
    """{output: predicted value} for one recipe, from the equations in trained()."""
    return {
        output: eq["start"] + sum(eq["effects"][key] * recipe[key] for key in INPUTS)
        for output, eq in trained().items()
    }


def read_formula(items):
    """What the app says about one formula. items is the formula as a list of ingredients with their %.

    state is "tested" (inside the tested range), "guide" (inside it, but with an oil, emulsifier or thickener that
    the 19 creams did not contain) or "outside", where no prediction is given."""
    amount = {i["id"]: i["pct"] for i in items}
    recipe = {key: round(amount.get(ing_id, 0), 2) for key, (_, ing_id) in INPUTS.items() if ing_id}
    recipe["oil_phase_pct"] = round(
        sum(i["pct"] for i in items if i["phase"] == "Oil" and i["cat"] != "Emulsifier"), 2
    )
    problems = outside_range(recipe)
    new_to_model = [
        i["short"] for i in items if i["pct"] > 0 and i["id"] not in IN_THE_PAPER and i["cat"] not in SMALL_ADDITIONS
    ]
    state = "outside" if problems else "guide" if new_to_model else "tested"
    return {
        "state": state,
        "recipe": recipe,
        "problems": problems,
        "new_to_model": new_to_model,
        "values": None if problems else predict(recipe),
    }


def web_data():
    """Everything the interactive pages need: the equations, the tested ranges, the 19 creams and the test results."""
    creams, ranges = load_data(), tested_range()
    return {
        "inputs": [
            {"key": key, "name": name, "id": ing_id, "low": ranges[key][0], "high": ranges[key][1]}
            for key, (name, ing_id) in INPUTS.items()
        ],
        "outputs": [
            {
                "key": key,
                "name": name,
                "unit": unit,
                **trained()[key],
                "effects": list(trained()[key]["effects"].values()),
            }
            for key, (name, unit) in OUTPUTS.items()
        ],
        "creams": creams[["formula", *INPUTS, *OUTPUTS]].to_dict("records"),
        "inPaper": sorted(IN_THE_PAPER),
        "smallAdditions": sorted(SMALL_ADDITIONS),
        "extra": {"recipe": EXTRA_CREAM, "measured": EXTRA_MEASURED, "predicted": predict(EXTRA_CREAM)},
        "modelTests": pd.read_csv(MODELS_FILE).to_dict("records"),
        "creamTests": pd.read_csv(CREAM_TESTS_FILE).to_dict("records"),
    }


if __name__ == "__main__":
    pd.set_option("display.width", 200, "display.max_columns", 20)
    cream_data = load_data()
    print(f"{len(cream_data)} creams, {len(cream_data[list(INPUTS)].drop_duplicates())} different recipes\n")

    overall_table, cream_table = test_models(cream_data)
    print("1) WHICH MODEL WORKS ON RECIPES IT HAS NOT SEEN?\n" + overall_table.to_string(index=False) + "\n")
    overall_table.to_csv(MODELS_FILE, index=False)
    cream_table.to_csv(CREAM_TESTS_FILE, index=False)

    print("2) THE EQUATIONS (amounts in %)")
    for output, eq in trained().items():
        print(f"   {output} = {eq['start']:.1f} " + " ".join(f"{e:+.1f} x {key}" for key, e in eq["effects"].items()))

    print("\n3) THE EXTRA CREAM THE AUTHORS MADE AFTERWARDS")
    for output, measured_value in EXTRA_MEASURED.items():
        guess = predict(EXTRA_CREAM)[output]
        print(
            f"   {output:16s} predicted {guess:7.1f}   measured {measured_value:7.1f}   off by {100 * abs(guess - measured_value) / measured_value:.1f} %"
        )
