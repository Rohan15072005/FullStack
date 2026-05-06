from django.urls import path
from . import views

urlpatterns = [
    path('', views.upload_csv),
    path('upload/', views.upload_csv),
    path('preview/', views.preview_csv),
    path('save/', views.save_csv),
    path('analytics/', views.analytics),
    path('student/', views.student_dashboard),  
]