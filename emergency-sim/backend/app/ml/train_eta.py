# backend/app/ml/train_eta.py      run from backend/:  python -m app.ml.train_eta
import joblib, pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from app.config import DATA_DIR
from app.ml.predict import MODEL_PATH, make_features

df = pd.read_csv(DATA_DIR / "trips.csv")
model = GradientBoostingRegressor(random_state=42)     # use the winner from your table
model.fit(make_features(df), df["actual_eta_s"] - df["astar_eta_s"])   # all the data
MODEL_PATH.parent.mkdir(exist_ok=True)
joblib.dump(model, MODEL_PATH)
print("saved", MODEL_PATH)
