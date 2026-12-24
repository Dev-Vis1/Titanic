import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import joblib
from sklearn.dummy import DummyClassifier
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app/main.py"


class AppTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.model = Path(directory.name) / "model.joblib"
        self.enterContext(patch.dict(os.environ, TITANIC_MODEL_PATH=str(self.model)))
        self.app = AppTest.from_file(str(APP), default_timeout=15)

    def test_missing_model(self):
        self.app.run()
        self.assertIn("Train the model", self.app.warning[0].value)

    def test_compare(self):
        joblib.dump(DummyClassifier().fit([[0] * 7], [1]), self.model)
        app = self.app.run()
        app.button[0].click().run()
        self.assertEqual(app.subheader[0].value, "Survived")
        app.number_input[0].set_value(42.0)
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertTrue(any("Previous prediction" in m.value for m in app.markdown))
