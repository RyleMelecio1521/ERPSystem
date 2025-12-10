from django.urls import path
from . import views
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('', views.home, name='home'),
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),

    # dashboards
    path("dashboard/superadmin/", views.superadmin_dashboard, name="superadmin_dashboard"),
    path("dashboard/admin/", views.admin_dashboard, name="admin_dashboard"),
    path("dashboard/manager/", views.manager_dashboard, name="manager_dashboard"),
    path("dashboard/superadmin/manage-users/", views.manage_users, name="manage_users"),
    
    # Supplier Management URLs
    path("dashboard/superadmin/manage-suppliers/", views.manage_suppliers, name="manage_suppliers"),
    path("dashboard/superadmin/suppliers/add/", views.add_supplier, name="add_supplier"),
    path("dashboard/superadmin/suppliers/toggle-status/<int:supplier_id>/", views.toggle_supplier_status, name="toggle_supplier_status"),
    path("dashboard/superadmin/suppliers/delete/<int:supplier_id>/", views.delete_supplier, name="delete_supplier"),
    
    # FIXED: Added missing trailing slash here
    path("dashboard/inventory/", views.inventory_dashboard, name="inventory_dashboard"),
    path("dashboard/inventory/create-requisition/", views.inventory_create_requisition, name="inventory_create_requisition"),
    path('override-stock/', views.override_stock, name='override_stock'),
    path("dashboard/staff/", views.staff_dashboard, name="staff_dashboard"), 
    path("dashboard/staff/create-requisition/", views.create_requisition, name="create_requisition"),
    path("dashboard/purchase-orders/", views.purchase_order_dashboard, name="purchase_order_dashboard"),
    path("api/get_requisition_items/", views.get_requisition_items, name="get_requisition_items"),
    path("dashboard/purchase-orders/create/", views.create_po, name="create_po"),
    path("dashboard/superadmin/employee/delete/<int:employee_id>/", views.delete_employee, name="delete_employee"),

    # Purchase Order specific URLs - use PO_views
    path("dashboard/purchase-orders/supplier-response/<int:po_id>/", views.update_supplier_response, name="update_supplier_response"),
    path("dashboard/purchase-orders/pdf/<int:po_id>/", views.view_po_pdf, name="view_po_pdf"),

    path("dashboard/inventory/incoming-deliveries/", views.incoming_deliveries, name="incoming_deliveries"),
    path("dashboard/inventory/mark-delivered/<int:po_id>/", views.mark_as_delivered, name="mark_as_delivered"),
    path("dashboard/inventory/submit-receiving/<int:po_id>/", views.submit_receiving_report, name="submit_receiving_report"),

    # Manager requisition URLs
    path("dashboard/manager/requisition/approve/<int:requisition_id>/", views.manager_views.approve_requisition, name="approve_requisition"),
    path("dashboard/manager/requisition/reject/<int:requisition_id>/", views.manager_views.reject_requisition, name="reject_requisition"),
    path("dashboard/manager/requisition/delete/<int:requisition_id>/", views.manager_views.delete_requisition, name="delete_requisition"),
    path("dashboard/manager/requisition/details/<int:requisition_id>/", views.manager_views.get_requisition_details, name="get_requisition_details"),
    path("dashboard/manager/requisition/update/<int:requisition_id>/", views.manager_views.update_requisition_items, name="update_requisition_items"),

     # Document Tracking URLs
    path("documents/", views.document_tracking, name="document_tracking"),
    path('ajax/document_search/', views.ajax_document_search, name='ajax_document_search'),
    path('documents/<int:pk>/', views.document_view, name='document_view'),
    path("pdf/<int:pk>/", views.serve_pdf, name="serve_pdf"),
    path("documents/approve/", views.document_approve_list, name="document_approve_list"),
    path("documents/approve/<int:pk>/", views.document_approve_detail, name="document_approve_detail"),
    path("documents/upload/", views.document_upload, name="document_upload"),

    path("api/po-details/<int:po_id>/", views.po_details_api, name="po_details_api"),
    path("api/receiving-details/<int:inspection_id>/", views.receiving_details_api, name="receiving_details_api"),
    path("api/return-slip-details/<int:return_slip_id>/", views.return_slip_details_api, name="return_slip_details_api"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)