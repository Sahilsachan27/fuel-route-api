
import os
import pandas as pd
from math import radians, sin, cos, sqrt, atan2
from functools import lru_cache

# ── Path to the CSV (relative to this file's location) 
_DATA_PATH = os.path.join(
    os.path.dirname(__file__), "..", "data", "fuel_prices.csv"
)

# ── US state approximate center coordinates (lat, lng) 
# Used to find the closest state to a (lat, lng) point on the route.
STATE_CENTERS: dict[str, tuple[float, float]] = {
    "AL": (32.806671, -86.791130), "AK": (61.370716, -152.404419),
    "AZ": (33.729759, -111.431221), "AR": (34.969704, -92.373123),
    "CA": (36.116203, -119.681564), "CO": (39.059811, -105.311104),
    "CT": (41.597782, -72.755371), "DE": (39.318523, -75.507141),
    "FL": (27.766279, -81.686783), "GA": (33.040619, -83.643074),
    "HI": (21.094318, -157.498337), "ID": (44.240459, -114.478828),
    "IL": (40.349457, -88.986137), "IN": (39.849426, -86.258278),
    "IA": (42.011539, -93.210526), "KS": (38.526600, -96.726486),
    "KY": (37.668140, -84.670067), "LA": (31.169960, -91.867805),
    "ME": (44.693947, -69.381927), "MD": (39.063946, -76.802101),
    "MA": (42.230171, -71.530106), "MI": (43.326618, -84.536095),
    "MN": (45.694454, -93.900192), "MS": (32.741646, -89.678696),
    "MO": (38.456085, -92.288368), "MT": (46.921925, -110.454353),
    "NE": (41.125370, -98.268082), "NV": (38.313515, -117.055374),
    "NH": (43.452492, -71.563896), "NJ": (40.298904, -74.521011),
    "NM": (34.840515, -106.248482), "NY": (42.165726, -74.948051),
    "NC": (35.630066, -79.806419), "ND": (47.528912, -99.784012),
    "OH": (40.388783, -82.764915), "OK": (35.565342, -96.928917),
    "OR": (44.572021, -122.070938), "PA": (40.590752, -77.209755),
    "RI": (41.680893, -71.511780), "SC": (33.856892, -80.945007),
    "SD": (44.299782, -99.438828), "TN": (35.747845, -86.692345),
    "TX": (31.054487, -97.563461), "UT": (40.150032, -111.862434),
    "VT": (44.045876, -72.710686), "VA": (37.769337, -78.169968),
    "WA": (47.400902, -121.490494), "WV": (38.491226, -80.954453),
    "WI": (44.268543, -89.616508), "WY": (42.755966, -107.302490),
}

# ── Module-level dataframe (loaded once) ────────────────────────────────────
_stations_df: pd.DataFrame | None = None
# Cheapest price per state: {"TX": 2.85, "IL": 3.10, ...}
_cheapest_by_state: dict[str, dict] | None = None


def _load_data() -> None:
    global _stations_df, _cheapest_by_state

    df = pd.read_csv(_DATA_PATH)
    df.columns = df.columns.str.strip()
    df["State"] = df["State"].str.strip().str.upper()
    df["City"] = df["City"].str.strip()
    df["Truckstop Name"] = df["Truckstop Name"].str.strip()
    df["Retail Price"] = pd.to_numeric(df["Retail Price"], errors="coerce")
    df = df.dropna(subset=["Retail Price"])

    # Keep only US states (filter out Canadian provinces in the CSV)
    us_states = set(STATE_CENTERS.keys())
    df = df[df["State"].isin(us_states)]

    # For each station ID keep the MINIMUM price (some IDs appear multiple times)
    df = df.sort_values("Retail Price").drop_duplicates(
        subset=["OPIS Truckstop ID"], keep="first"
    )

    _stations_df = df

    # Build cheapest-per-state lookup (the best station in each state)
    cheapest: dict[str, dict] = {}
    for state, group in df.groupby("State"):
        best_row = group.nsmallest(1, "Retail Price").iloc[0]
        cheapest[state] = {
            "station_name": best_row["Truckstop Name"],
            "city": best_row["City"],
            "state": state,
            "address": best_row["Address"],
            "price_per_gallon": round(float(best_row["Retail Price"]), 4),
            "lat": STATE_CENTERS[state][0],
            "lng": STATE_CENTERS[state][1],
        }
    _cheapest_by_state = cheapest


def get_stations_df() -> pd.DataFrame:
    if _stations_df is None:
        _load_data()
    return _stations_df


def get_cheapest_by_state() -> dict[str, dict]:
    if _cheapest_by_state is None:
        _load_data()
    return _cheapest_by_state


# ── Haversine distance ───────────────────────────────────────────────────────

def haversine(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Return great-circle distance in miles between two (lat, lng) points."""
    R = 3958.8  # Earth radius in miles
    lat1, lng1, lat2, lng2 = map(radians, [lat1, lng1, lat2, lng2])
    dlat = lat2 - lat1
    dlng = lng2 - lng1
    a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlng / 2) ** 2
    return R * 2 * atan2(sqrt(a), sqrt(1 - a))


# ── State resolver 

@lru_cache(maxsize=4096)
def nearest_state(lat: float, lng: float) -> str:
    """
    Return the US state abbreviation whose center is closest to (lat, lng).
    Cached with lru_cache so repeated calls for the same point are O(1).
    """
    best_state = "TX"
    best_dist = float("inf")
    for state, (slat, slng) in STATE_CENTERS.items():
        d = haversine(lat, lng, slat, slng)
        if d < best_dist:
            best_dist = d
            best_state = state
    return best_state


def find_cheapest_near_point(
    lat: float,
    lng: float,
    exclude_states: set[str] | None = None,
) -> dict | None:
    
    cheapest = get_cheapest_by_state()
    if exclude_states is None:
        exclude_states = set()

    state = nearest_state(round(lat, 3), round(lng, 3))
    if state not in exclude_states and state in cheapest:
        return cheapest[state]

    # Fallback: find cheapest station in any state, sorted by distance to point
    candidates = [
        (haversine(lat, lng, slat, slng), s)
        for s, (slat, slng) in STATE_CENTERS.items()
        if s not in exclude_states and s in cheapest
    ]
    candidates.sort()
    if candidates:
        return cheapest[candidates[0][1]]
    return None
