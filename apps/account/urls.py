from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from apps.account.views import LogoutViewSet, MeViewSet, RegisterViewSet

app_name = "accounts"

urlpatterns = [
    path("register/", RegisterViewSet.as_view({"post": "register"}), name="register"),
    path("me/", MeViewSet.as_view({"get": "me"}), name="me"),
    path("token/", TokenObtainPairView.as_view(), name="token-obtain"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("logout/", LogoutViewSet.as_view({"post": "logout"}), name="logout"),
]
