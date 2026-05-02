from .fuel_finder import (
    haversine,
    find_cheapest_near_point,
    nearest_state,
    get_cheapest_by_state,
)

TANK_RANGE_MILES = 500.0
FUEL_EFFICIENCY_MPG = 10.0
CHECK_INTERVAL = 1
SAFETY_BUFFER_MILES = 80.0


def _segment_distances(
    route_points: list[tuple[float, float]],
) -> list[float]:
    """
    Return a list of cumulative distances (miles) from the start for each
    point in route_points.  Index 0 → 0.0 miles.
    """
    cum = [0.0]
    for i in range(1, len(route_points)):
        lat1, lng1 = route_points[i - 1]
        lat2, lng2 = route_points[i]
        cum.append(cum[-1] + haversine(lat1, lng1, lat2, lng2))
    return cum


def plan_fuel_stops(
    route_points: list[tuple[float, float]],
    total_miles: float,
) -> tuple[list[dict], float]:
    
    if not route_points:
        return [], 0.0

    cum_dist = _segment_distances(route_points)
    n = len(route_points)

    fuel_remaining = TANK_RANGE_MILES  
    fuel_stops: list[dict] = []
    total_cost = 0.0
    last_stop_idx = 0   

    cheapest_by_state = get_cheapest_by_state()

    i = 1
    while i < n:
        lat, lng = route_points[i]
        miles_here = cum_dist[i]
        miles_since_last = cum_dist[i] - cum_dist[last_stop_idx]

        fuel_remaining = TANK_RANGE_MILES - miles_since_last

        miles_to_end = total_miles - miles_here

        # ── Case 1: we can reach the destination → no more stops needed ──
        if fuel_remaining >= miles_to_end:
            break

        # ── Case 2: tank is getting low — need to decide about fuelling ──
        if fuel_remaining > SAFETY_BUFFER_MILES:
            i += 1
            continue

        # ── Case 3: must fuel up soon 
        # Find cheapest station at or near current position
        station = find_cheapest_near_point(lat, lng)
        if station is None:
            i += 1
            continue

        # Look ahead: is there a cheaper option within the remaining range?
        # Scan the next portion of the route for a better price.
        best_station = station
        look_ahead_limit = cum_dist[i] + (fuel_remaining - SAFETY_BUFFER_MILES)

        for j in range(i + 1, n):
            if cum_dist[j] > look_ahead_limit:
                break
            candidate_state = nearest_state(
                round(route_points[j][0], 3),
                round(route_points[j][1], 3),
            )
            if candidate_state in cheapest_by_state:
                candidate = cheapest_by_state[candidate_state]
                if candidate["price_per_gallon"] < best_station["price_per_gallon"]:
                    best_station = candidate
                    # Update i to the cheaper stop location
                    i = j

        # ── Record the fuel stop 
        # Fuel up to full tank
        gallons = (TANK_RANGE_MILES - fuel_remaining) / FUEL_EFFICIENCY_MPG
        # More precisely: we buy enough to fill the tank
        gallons_to_fill = (TANK_RANGE_MILES - fuel_remaining) / 1.0
       
        gallons_purchased = (TANK_RANGE_MILES - fuel_remaining) / FUEL_EFFICIENCY_MPG
        stop_cost = gallons_purchased * best_station["price_per_gallon"]

        fuel_stops.append({
            "station_name": best_station["station_name"],
            "city": best_station["city"],
            "state": best_station["state"],
            "address": best_station.get("address", ""),
            "price_per_gallon": best_station["price_per_gallon"],
            "miles_from_start": round(cum_dist[i], 1),
            "gallons_purchased": round(gallons_purchased, 2),
            "stop_cost_usd": round(stop_cost, 2),
            "tank_after_stop_miles": TANK_RANGE_MILES,
            "lat": best_station["lat"],
            "lng": best_station["lng"],
        })

        total_cost += stop_cost
        last_stop_idx = i
        # Reset scan from here
        i += 1

    # ── Final leg: fuel for remaining miles after last stop 
    # The total fuel cost includes the fuel consumed on the final leg
    # (we assume we start with whatever we had at the last stop).
    # Add cost of fuel consumed on the entire trip not already captured.
    total_gallons_trip = total_miles / FUEL_EFFICIENCY_MPG
    total_cost_recalculated = _recalculate_total_cost(
        fuel_stops, total_miles, cheapest_by_state, route_points, cum_dist
    )

    return fuel_stops, round(total_cost_recalculated, 2)


def _recalculate_total_cost(
    fuel_stops: list[dict],
    total_miles: float,
    cheapest_by_state: dict,
    route_points: list[tuple[float, float]],
    cum_dist: list[float],
) -> float:
    """
    Accurate total cost calculation:
    We pay for every gallon consumed (total_miles / 10 mpg).
    Each gallon is priced at the station where it was purchased.

    Leg 0 : start → stop[0]   → paid at stop[0] price
    Leg k : stop[k-1] → stop[k] → paid at stop[k] price
    Leg N : stop[-1] → end    → paid at cheapest station on final leg
                                 (or start price if no more stops)
    """
    if not fuel_stops:
        # No stops: just price the whole trip at the cheapest overall station
        if not cheapest_by_state:
            return 0.0
        avg_price = sum(s["price_per_gallon"] for s in cheapest_by_state.values()) / len(cheapest_by_state)
        return (total_miles / FUEL_EFFICIENCY_MPG) * avg_price

    total_cost = 0.0
    prev_miles = 0.0

    for stop in fuel_stops:
        leg_miles = stop["miles_from_start"] - prev_miles
        gallons = leg_miles / FUEL_EFFICIENCY_MPG
        total_cost += gallons * stop["price_per_gallon"]
        prev_miles = stop["miles_from_start"]

    # Final leg: miles from last stop to destination
    final_leg_miles = total_miles - prev_miles
    # Price the final leg at the last stop's price
    final_price = fuel_stops[-1]["price_per_gallon"]
    total_cost += (final_leg_miles / FUEL_EFFICIENCY_MPG) * final_price

    return total_cost
