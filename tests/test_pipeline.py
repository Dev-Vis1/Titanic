import tempfile
import unittest
from pathlib import Path

import joblib
import pandas as pd

from src.titanic.pipeline import features, predict, train


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.frame = pd.DataFrame({
            "Pclass": [1, 2, 3, 1], "Sex": ["female", "male"] * 2,
            "Age": [22, None, 45, 37], "Fare": [10, 12, 14, 16],
            "SibSp": 0, "Parch": 1, "Embarked": ["S", "C", None, "Q"],
            "Survived": [1, 0, 1, 0], "PassengerId": range(4),
        })

    def test_feature_contract(self):
        self.assertNotIn("Survived", features(self.frame))
        self.assertNotIn("PassengerId", features(self.frame))
        with self.assertRaisesRegex(ValueError, "Age"):
            features(self.frame.drop(columns="Age"))

    def test_repeatable_training_and_inference(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            source = directory / "train.csv"
            pd.concat([self.frame] * 5).to_csv(source, index=False)
            reports, outputs = [], []
            passengers = self.frame.drop(columns="Survived").assign(Embarked="X", Fare=float("nan"))
            for _ in range(2):
                reports.append(train(source, directory))
                model = joblib.load(directory / "model.joblib")
                outputs.append(predict(model, passengers).tolist())
            self.assertEqual(reports[0], reports[1])
            self.assertEqual(outputs[0], outputs[1])
            self.assertEqual(outputs[0], [1, 0, 1, 0])
