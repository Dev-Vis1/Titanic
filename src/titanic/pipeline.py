"""Train and score Titanic classifiers on raw passenger records."""
import argparse
import hashlib
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.tree import DecisionTreeClassifier

NUMERIC = ["Pclass", "Age", "SibSp", "Parch", "Fare"]
CATEGORICAL = ["Sex", "Embarked"]
SEED = 42


def features(frame):
    required = NUMERIC + CATEGORICAL
    missing = sorted(set(required) - set(frame))
    if missing:
        raise ValueError(f"Missing passenger columns: {missing}")
    return frame[required]


def build_pipeline(classifier):
    categories = make_pipeline(
        SimpleImputer(strategy="most_frequent"),
        OneHotEncoder(handle_unknown="ignore"),
    )
    preprocessing = ColumnTransformer([
        ("numeric", SimpleImputer(strategy="median"), NUMERIC),
        ("categories", categories, CATEGORICAL),
    ])
    return make_pipeline(preprocessing, classifier)


def train(source, directory):
    frame = pd.read_csv(source)
    X = features(frame)
    y = frame["Survived"]
    if set(y) != {0, 1}:
        raise ValueError("Survived must contain both binary classes and no missing labels")
    X_fit, X_val, y_fit, y_val = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=SEED
    )
    candidates = {
        "decision_tree": DecisionTreeClassifier(random_state=SEED),
        "random_forest": RandomForestClassifier(n_estimators=100, random_state=SEED),
    }
    scores = {}
    for name, classifier in candidates.items():
        pipeline = build_pipeline(classifier)
        predictions = pipeline.fit(X_fit, y_fit).predict(X_val)
        scores[name] = {
            "accuracy": accuracy_score(y_val, predictions),
            "f1": f1_score(y_val, predictions, zero_division=0),
        }

    winner = max(scores, key=lambda name: scores[name]["accuracy"])
    model = build_pipeline(candidates[winner]).fit(X, y)
    report = {
        "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "seed": SEED,
        "training_rows": len(X_fit),
        "validation_rows": len(X_val),
        "validation": scores,
        "selected": winner,
        "refit_rows": len(X),
    }
    directory.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, directory / "model.joblib")
    (directory / "metrics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def predict(model, passengers):
    return model.predict(features(passengers))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["train", "predict"])
    parser.add_argument("--input", type=Path)
    parser.add_argument("--artifacts", type=Path, default=Path("artifacts"))
    args = parser.parse_args()
    if args.command == "train":
        print(json.dumps(train(args.input or Path("Data/train.csv"), args.artifacts), indent=2))
    else:
        frame = pd.read_csv(args.input or Path("Data/test.csv"))
        model = joblib.load(args.artifacts / "model.joblib")
        output = frame[["PassengerId"]].copy()
        output["Survived"] = predict(model, frame)
        path = args.artifacts / "predictions.csv"
        output.to_csv(path, index=False)
        print(f"Wrote {len(output)} predictions to {path}")


if __name__ == "__main__":
    main()
