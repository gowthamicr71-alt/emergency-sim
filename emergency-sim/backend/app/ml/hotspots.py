# backend/app/ml/hotspots.py      run from backend/:  python -m app.ml.hotspots
import json
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN, KMeans
from app.config import DATA_DIR
from app.db.session import db_engine

pts = pd.read_sql("SELECT lat, lon FROM incident", db_engine)
X = pts[["lat", "lon"]].to_numpy()

ks = range(2, 11)                                         # elbow method for k
inertia = [KMeans(n_clusters=k, n_init=10, random_state=42).fit(X).inertia_ for k in ks]
plt.plot(list(ks), inertia, "o-"); plt.xlabel("k"); plt.ylabel("inertia")
plt.savefig(DATA_DIR / "elbow.png", dpi=150)

K = 5                                                     # set this where the curve bends
km = KMeans(n_clusters=K, n_init=10, random_state=42).fit(X)
counts = np.bincount(km.labels_)

# DBSCAN for irregular shapes: 300 m radius, haversine needs radians
db = DBSCAN(eps=0.3 / 6371.0, min_samples=5, metric="haversine",
            algorithm="ball_tree").fit(np.radians(X))
print("DBSCAN clusters:", len(set(db.labels_)) - (1 if -1 in db.labels_ else 0),
      " noise points:", int((db.labels_ == -1).sum()))

features = [{"type": "Feature",
             "geometry": {"type": "Point", "coordinates": [float(lon), float(lat)]},
             "properties": {"cluster": i, "incidents": int(n)}}
            for i, ((lat, lon), n) in enumerate(zip(km.cluster_centers_, counts))]
with open(DATA_DIR / "hotspots.geojson", "w") as f:
    json.dump({"type": "FeatureCollection", "features": features}, f, indent=2)
print("wrote hotspots.geojson")
