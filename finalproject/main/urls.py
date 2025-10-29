from django.urls import path
from . import views
from .views import staff_views

urlpatterns = [
    path('', views.home, name='home'),
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),

    # dashboards
    path("dashboard/superadmin/", views.superadmin_dashboard, name="superadmin_dashboard"),
    path("dashboard/admin/", views.admin_dashboard, name="admin_dashboard"),
    path("dashboard/manager/", views.manager_dashboard, name="manager_dashboard"),
    path("dashboard/staff/", views.staff_dashboard, name="staff_dashboard"),
    path("dashboard/superadmin/manage-users/", views.manage_users, name="manage_users"),

    # requisitions (staff)
    path("requisitions/create/", staff_views.create_requisition, name="create_requisition"),
    path("requisitions/my/", staff_views.my_requisitions, name="my_requisitions"),
    path("requisitions/<int:requisition_id>/", staff_views.requisition_detail, name="requisition_detail"),

    # ...other existing routes (branches, employees, etc.)...
]
