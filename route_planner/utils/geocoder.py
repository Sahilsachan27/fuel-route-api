
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut, GeocoderServiceError
import time

_geolocator = Nominatim(user_agent="fuel_route_api_v1", timeout=10)
_cache: dict[str, tuple[float, float]] = {}


def geocode(location: str) -> tuple[float, float]:
    """
    Return (latitude, longitude) for a given US location string.
    Raises ValueError if the location cannot be resolved.
    """
    key = location.strip().lower()
    if key in _cache:
        return _cache[key]

    # Try with ", USA" suffix for better accuracy
    query = f"{location.strip()}, USA"
    try:
        result = _geolocator.geocode(query, country_codes="us")
        if result is None:
            # Fallback: try without suffix
            result = _geolocator.geocode(location.strip())
        if result is None:
            raise ValueError(f"Could not geocode location: '{location}'")
        coords = (result.latitude, result.longitude)
        _cache[key] = coords
        return coords
    except GeocoderTimedOut:
        # One retry on timeout
        time.sleep(1)
        result = _geolocator.geocode(query, country_codes="us")
        if result is None:
            raise ValueError(f"Geocoding timed out for: '{location}'")
        coords = (result.latitude, result.longitude)
        _cache[key] = coords
        return coords
    except GeocoderServiceError as e:
        raise ValueError(f"Geocoding service error for '{location}': {e}")
