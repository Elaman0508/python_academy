from django.urls import include, path, re_path

from .spa import spa

urlpatterns = [
    path("api/", include("stages.api_urls")),
    re_path(r"^(?!api/).*$", spa),
]
