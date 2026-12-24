FROM titanic:local
ENV TITANIC_MODEL_PATH=/opt/titanic/model.joblib
COPY --chmod=0444 model.joblib /opt/titanic/model.joblib
