from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from main.models import (
    Employee,
    Supplier,
    Branch,
    Activity,
    Item,
    StockOverrideRequest,
    Requisition,
    PurchaseOrder,
)

# DELETE EMPLOYEE FUNCTION
def delete_employee(request, employee_id):
    if request.method == 'POST':
        employee = get_object_or_404(Employee, pk=employee_id)
        employee.delete()
        messages.success(request, "Employee deleted successfully.")
    return redirect('superadmin_dashboard')

# SUPPLIER MANAGEMENT FUNCTIONS
def manage_suppliers(request):
    """View for managing suppliers"""
    employee = None
    branch_name = "Unknown"
    role = None

    DEPARTMENT_CHOICES = [
        ('Inventory', 'Inventory'),
        ('Purchasing', 'Purchasing'),
        ('HR', 'HR'),
        ('Accounting', 'Accounting'),
        ('IT', 'IT'),
    ]

    # Get logged-in employee
    employee_id = request.session.get("employee_id")
    if employee_id:
        try:
            employee = Employee.objects.get(employee_id=employee_id)
            branch_name = employee.branch.name if employee.branch else "Unknown"
            role = employee.role
        except Employee.DoesNotExist:
            employee = None

    # Get all suppliers for the template
    suppliers = Supplier.objects.all().order_by('-created_at')
    
    # Get all the other data that the template needs
    branches = Branch.objects.all()
    employees = Employee.objects.select_related("branch").all()
    total_employees = employees.count()
    total_branches = branches.count()
    total_reports = 0
    logs = Activity.objects.select_related("actor_employee").order_by('-created_at')[:50]

    role_counts = {
        'SuperAdmin': employees.filter(role='SuperAdmin').count(),
        'Admin': employees.filter(role='Admin').count(),
        'Manager': employees.filter(role='Manager').count(),
        'Staff': employees.filter(role='Staff').count(),
    }

    role_percent = {k: int(round((v / total_employees) * 100)) if total_employees else 0 for k, v in role_counts.items()}
    
    # Pending approvals data
    pending_items = Item.objects.filter(status="Pending")
    pending_overrides = StockOverrideRequest.objects.filter(status='Pending').select_related('inventory', 'requested_by')
    pending_requisition = Requisition.objects.filter(status="Pending", is_deleted=False).select_related("requested_by", "branch", "approved_by", "deleted_by").prefetch_related("items__item")
    pending_purchase_orders = PurchaseOrder.objects.filter(status='Pending').select_related('supplier', 'branch', 'created_by')

    pending_approvals = {
        "items": pending_items,
        "overrides": pending_overrides,
        "requisition": pending_requisition,
        "purchase_orders": pending_purchase_orders,
    }

    return render(request, "main/superadmin.html", {
        "employee": employee,
        "branch_name": branch_name,
        "role": role,
        "total_employees": total_employees,
        "total_branches": total_branches,
        "total_reports": total_reports,
        "role_counts": role_counts,
        "role_percent": role_percent,
        "branches": branches,
        "employees": employees,
        "suppliers": suppliers,
        "pending_approvals": pending_approvals,
        "department_choices": DEPARTMENT_CHOICES,
        "logs": logs,
        "active_section": "manage-suppliers"
    })

def add_supplier(request):
    """Handle adding new suppliers"""
    if request.method == "POST":
        name = request.POST.get("name")
        contact_person = request.POST.get("contact_person")
        email = request.POST.get("email")
        phone_number = request.POST.get("phone_number")
        address = request.POST.get("address")
        
        try:
            supplier = Supplier.objects.create(
                name=name,
                contact_person=contact_person,
                email=email,
                phone_number=phone_number,
                address=address,
                is_active=True
            )
            messages.success(request, f"Supplier '{name}' added successfully!")
        except Exception as e:
            messages.error(request, f"Error adding supplier: {str(e)}")
    
    return redirect("manage_suppliers")

def toggle_supplier_status(request, supplier_id):
    """Toggle supplier active/inactive status"""
    if request.method == "POST":
        supplier = get_object_or_404(Supplier, supplier_id=supplier_id)
        supplier.is_active = not supplier.is_active
        supplier.save()
        
        status = "activated" if supplier.is_active else "deactivated"
        messages.success(request, f"Supplier '{supplier.name}' {status} successfully!")
    
    return redirect("manage_suppliers")

def delete_supplier(request, supplier_id):
    """Delete a supplier"""
    if request.method == "POST":
        supplier = get_object_or_404(Supplier, supplier_id=supplier_id)
        supplier_name = supplier.name
        supplier.delete()
        messages.success(request, f"Supplier '{supplier_name}' deleted successfully!")
    
    return redirect("manage_suppliers")