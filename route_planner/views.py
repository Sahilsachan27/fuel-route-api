"""
views.py
Single API endpoint: POST /api/plan/

Request body (JSON):
  {
    "start": "Chicago, IL",
    "finish": "Dallas, TX"
  }

Response (JSON):
  {
    "start": "Chicago, IL",
    "finish": "Dallas, TX",
    "start_coords": {"lat": 41.85, "lng": -87.65},
    "finish_coords": {"lat": 32.78, "lng": -96.80},
    "total_miles": 917.4,
    "total_fuel_cost_usd": 278.50,
    "estimated_drive_hours": 13.2,
    "fuel_stops": [ ... ],
    "route_polyline": [ {"lat": 41.85, "lng": -87.65}, ... ]
  }
"""

import time
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from .utils.geocoder import geocode
from .utils.router import get_route
from .utils.optimizer import plan_fuel_stops


@api_view(["POST"])
def plan_route(request):
    """
    Main endpoint.  Accepts POST with JSON body containing 'start' and 'finish'.
    Returns the optimal fuel stop plan for the route.
    """
    t_start = time.perf_counter()

    #Parse & validate input
    start_loc = request.data.get("start", "").strip()
    finish_loc = request.data.get("finish", "").strip()

    if not start_loc or not finish_loc:
        return Response(
            {"error": "Both 'start' and 'finish' fields are required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if start_loc.lower() == finish_loc.lower():
        return Response(
            {"error": "'start' and 'finish' locations must be different."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    #Geocode start & finish 
    try:
        start_coords = geocode(start_loc)
        finish_coords = geocode(finish_loc)
    except ValueError as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    #Get route from ORS (ONE API call)
    try:
        route_points, total_miles, duration_minutes = get_route(
            start_coords, finish_coords
        )
    except RuntimeError as e:
        return Response({"error": str(e)}, status=status.HTTP_502_BAD_GATEWAY)

    #Plan optimal fuel stops
    fuel_stops, total_cost = plan_fuel_stops(route_points, total_miles)

    elapsed = round(time.perf_counter() - t_start, 3)

    #Build response
    return Response(
        {
            "start": start_loc,
            "finish": finish_loc,
            "start_coords": {
                "lat": round(start_coords[0], 6),
                "lng": round(start_coords[1], 6),
            },
            "finish_coords": {
                "lat": round(finish_coords[0], 6),
                "lng": round(finish_coords[1], 6),
            },
            "total_miles": round(total_miles, 1),
            "estimated_drive_hours": round(duration_minutes / 60, 1),
            "total_fuel_cost_usd": total_cost,
            "vehicle_specs": {
                "tank_range_miles": 500,
                "fuel_efficiency_mpg": 10,
                "total_gallons_consumed": round(total_miles / 10, 2),
            },
            "fuel_stops_count": len(fuel_stops),
            "fuel_stops": fuel_stops,
            "route_polyline": [
                {"lat": round(lat, 6), "lng": round(lng, 6)}
                for lat, lng in route_points
            ],
            "meta": {
                "response_time_seconds": elapsed,
                "external_api_calls": 1,  # ORS called exactly once
            },
        },
        status=status.HTTP_200_OK,
    )
