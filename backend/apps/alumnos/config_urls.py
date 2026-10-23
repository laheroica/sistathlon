from django.urls import path
from .views import (
    NegocioConfigView, SedeListCreateView, SedeDetailView,
    ComercioListCreateView, ComercioDetailView,
)

urlpatterns = [
    path('negocio/', NegocioConfigView.as_view(), name='negocio-config'),
    path('sedes/', SedeListCreateView.as_view(), name='sede-list'),
    path('sedes/<int:pk>/', SedeDetailView.as_view(), name='sede-detail'),
    path('comercios/', ComercioListCreateView.as_view(), name='comercio-list'),
    path('comercios/<int:pk>/', ComercioDetailView.as_view(), name='comercio-detail'),
]
