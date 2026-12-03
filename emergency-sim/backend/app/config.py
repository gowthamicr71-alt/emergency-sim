# COPY of Ryan's file, taken from his guide so Gowthami's code can run.
# Ryan owns it: don't commit your copy; use his version once it is on main.
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.getenv("DATA_DIR", ROOT / "data"))

AREA_CENTER = (12.9300, 77.5830)   # Jayanagar, Bengaluru (lat, lon)
AREA_DIST_M = 3000                 # 3 km each way: about a 6 x 6 km box

TICK_REAL_S = 1.0                  # one tick per real second
SIM_SPEED = 10                     # sim seconds per real second (slider 1-60)
RATE_PER_HOUR = 6                  # Poisson lambda for incidents
SEEDS = [1, 2, 3, 4, 5]

DB_URL = os.getenv("DB_URL", "postgresql+psycopg2://sim:sim@localhost:5432/emergency_sim")
DB_ENABLED = os.getenv("DB_ENABLED", "1") == "1"
GREEN_CORRIDOR = True
