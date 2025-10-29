from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),

    # dashboards
    path("dashboard/superadmin/", views.superadmin_dashboard, name="superadmin_dashboard"),
    path("dashboard/manager/", views.manager_dashboard, name="manager_dashboard"),
    path("dashboard/staff/", views.staff_dashboard, name="staff_dashboard"),
    path("dashboard/superadmin/manage-users/", views.manage_users, name="manage_users"),
    path("dashboard/inventory", views.inventory_dashboard, name="inventory_dashboard"),
    path('override-stock/', views.override_stock, name='override_stock'),
]
