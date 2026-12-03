from django.urls import path

from . import views

urlpatterns = [
    path('dashboard/', views.dashboard, name='dashboard'),
    path('consultations/', views.consultation_list, name='consultation_list'),
    path('consultations/new/', views.consultation_create, name='consultation_create'),
    path('consultations/pool/', views.pool, name='pool'),
    path('consultations/<int:pk>/', views.consultation_detail, name='consultation_detail'),
    path('consultations/<int:pk>/accept/', views.accept, name='accept'),
    path('consultations/<int:pk>/respond/', views.respond, name='respond'),
    path('consultations/<int:pk>/message/', views.post_message, name='post_message'),
    path('consultations/<int:pk>/close/', views.close, name='close'),
    path('manage/users/', views.user_list, name='user_list'),
    path('manage/users/<int:pk>/', views.user_detail, name='user_detail'),
]
