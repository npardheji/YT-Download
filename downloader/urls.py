from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("metadata/", views.fetch_metadata, name="fetch_metadata"),
    path("download/", views.download_media, name="download_media"),
]
