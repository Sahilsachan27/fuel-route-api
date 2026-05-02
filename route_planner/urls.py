from django.urls import path
from . import views

urlpatterns = [
    path("plan/", views.plan_route, name="plan_route"),
]
