from django.apps import AppConfig


class RoutePlannerConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "route_planner"

    def ready(self):
        
        from .utils.fuel_finder import get_stations_df, get_cheapest_by_state
        get_stations_df()
        get_cheapest_by_state()
