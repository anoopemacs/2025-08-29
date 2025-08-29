from django.urls import path
from . import views

urlpatterns = [
    # Setup endpoints for creating users and groups
    path('users/', views.create_user, name='create_user'),
    path('groups/', views.create_group, name='create_group'),

    # Core functional endpoints
    path('groups/<int:group_id>/expenses/', views.add_expense, name='add_expense'),
    path('groups/<int:group_id>/balances/', views.get_group_balances, name='get_group_balances'),
    path('groups/<int:group_id>/settle/', views.settle_up, name='settle_up'),
]
