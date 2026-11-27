from django.urls import path

from analytics import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("criteria/", views.criteria, name="criteria"),
    path("criteria/new/", views.criterion_form, name="criterion_new"),
    path("criteria/<int:pk>/", views.criterion_form, name="criterion_edit"),
    path("criteria/<int:pk>/delete/", views.criterion_delete, name="criterion_delete"),
    path("monitoring/", views.monitoring, name="monitoring"),
    path("monitoring/new/", views.observation_form, name="observation_new"),
    path("monitoring/<int:pk>/", views.observation_form, name="observation_edit"),
    path("segments/new/", views.segment_form, name="segment_new"),
]
