"""
router.py
Makes a SINGLE call to OpenRouteService (ORS) to retrieve:
  - Full route polyline as a list of (lat, lng) tuples
  - Total route distance in miles
  - Total route duration in minutes

Free tier: https://openrouteservice.org — 2000 requests/day, no credit card.
"""

import requests
from django.conf import settings


ORS_DIRECTIONS_URL = "https://api.openrouteservice.org/v2/directions/driving-car/geojson"

# Thin out the polyline to avoid sending thousands of points in the response.
# ORS returns one point roughly every 20–100 meters; we sample every Nth point.
POLYLINE_SAMPLE_RATE = 10  # keep 1 in every 10 points (~200m resolution)


def get_route(
    start_coords: tuple[float, float],
    end_coords: tuple[float, float],
) -> tuple[list[tuple[float, float]], float, float]:
    """
    Call ORS once and return:
      (route_points, distance_miles, duration_minutes)

    route_points: sampled list of (lat, lng) — used for map rendering
                  and for finding nearby fuel stations along the way.
    distance_miles: total driving distance.
    duration_minutes: estimated drive time.

    Raises RuntimeError on API failure.
    """
    api_key = settings.ORS_API_KEY
    if not api_key:
        raise RuntimeError(
            "ORS_API_KEY is not set. Add it to your .env file:\n"
            "  ORS_API_KEY=your_key_here"
        )

    # ORS expects coordinates as [longitude, latitude]
    payload = {
        "coordinates": [
            [start_coords[1], start_coords[0]],
            [end_coords[1], end_coords[0]],
        ]
    }

    headers = {
        "Authorization": api_key,
        "Content-Type": "application/json",
        "Accept": "application/json, application/geo+json",
    }

    try:
        response = requests.post(
            ORS_DIRECTIONS_URL,
            json=payload,
            headers=headers,
            timeout=15,
        )
        response.raise_for_status()
    except requests.exceptions.HTTPError as e:
        body = e.response.text if e.response else "no body"
        raise RuntimeError(f"ORS API error {e.response.status_code}: {body}") from e
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"ORS request failed: {e}") from e

    data = response.json()

    try:
        feature = data["features"][0]
        summary = feature["properties"]["summary"]
        raw_coords = feature["geometry"]["coordinates"]  # list of [lng, lat]
    except (KeyError, IndexError) as e:
        raise RuntimeError(f"Unexpected ORS response structure: {e}") from e

    distance_miles = summary["distance"] * 0.000621371
    duration_minutes = summary["duration"] / 60.0

    # Convert [lng, lat] → (lat, lng) and sample the polyline
    all_points: list[tuple[float, float]] = [
        (c[1], c[0]) for c in raw_coords
    ]

    # Always keep first and last point; sample the middle
    if len(all_points) > 2:
        sampled = (
            [all_points[0]]
            + all_points[1:-1:POLYLINE_SAMPLE_RATE]
            + [all_points[-1]]
        )
    else:
        sampled = all_points

    return sampled, distance_miles, duration_minutes
