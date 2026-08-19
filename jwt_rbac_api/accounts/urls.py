from rest_framework.routers import DefaultRouter

from .views import RegisterView, UserViewSet
from django.urls import path

router = DefaultRouter()
router.register("users", UserViewSet, basename="user")

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
] + router.urls
