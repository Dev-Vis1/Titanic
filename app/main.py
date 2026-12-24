"""Interactive Titanic passenger predictions."""
import os
from pathlib import Path

import joblib
import pandas as pd
import streamlit as st

from src.titanic.pipeline import predict

DEFAULT_MODEL = Path(__file__).resolve().parents[1] / "artifacts" / "model.joblib"
MODEL = Path(os.environ.get("TITANIC_MODEL_PATH", DEFAULT_MODEL))
PORTS = {"Southampton": "S", "Cherbourg": "C", "Queenstown": "Q"}
CLASSES = {"First": 1, "Second": 2, "Third": 3}


@st.cache_resource(max_entries=1)
def load_model(path, modified_ns):
    """Invalidate the cached pipeline when training replaces the file."""
    return joblib.load(path)


st.set_page_config(page_title="Titanic | Passenger explorer", page_icon=":material/directions_boat:")
st.caption(":material/directions_boat:  RMS TITANIC   /   APRIL 1912")
st.title("Titanic survival predictor")
st.write("Create a passenger profile, then change one detail to compare predictions.")

if not MODEL.is_file():
    st.warning("Train the model from the project root before making predictions.")
    st.code("python -m src.titanic.pipeline train", language="shell")
    st.stop()

with st.form("passenger"):
    left, right = st.columns(2)
    sex = left.segmented_control("Sex", ["Female", "Male"], default="Female", required=True)
    cabin = right.segmented_control("Ticket class", list(CLASSES), default="Third", required=True)
    age = left.number_input("Age in years", 0.0, 100.0, 28.0, step=1.0)
    fare = right.number_input("Ticket fare (£)", 0.0, value=7.25, step=0.25)
    siblings = left.number_input("Siblings and spouses aboard", 0, 8, 0)
    parents = right.number_input("Parents and children aboard", 0, 6, 0)
    port = st.segmented_control("Boarding port", list(PORTS), default="Southampton", required=True)
    submitted = st.form_submit_button("Predict survival", type="primary", width="stretch")

if submitted:
    passenger = dict(Sex=sex.lower(), Pclass=CLASSES[cabin], Age=age, Fare=fare,
                     SibSp=siblings, Parch=parents, Embarked=PORTS[port])
    model = load_model(MODEL, MODEL.stat().st_mtime_ns)
    survived = predict(model, pd.DataFrame([passenger]))[0]
    outcome = "Survived" if survived else "Did not survive"
    summary = (f"{sex}, age {age:g} · {cabin} class · £{fare:.2f} · {port}  \n"
               f"Siblings/spouses {siblings} · Parents/children {parents}")
    previous = st.session_state.get("last")
    st.session_state.last = outcome, summary
    with st.container(border=True):
        st.caption("MODEL PREDICTION")
        st.subheader(outcome)
        st.write(summary)
        if previous:
            st.divider()
            st.write(f"Previous prediction — **{previous[0]}**")
            st.caption(previous[1])

st.caption("This model learned patterns in historical passenger records. Predictions can reflect "
           "biases in those records and cannot establish what caused an individual to survive.")
