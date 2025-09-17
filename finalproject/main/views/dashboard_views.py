from django.shortcuts import render
from ..models import Employee, Branch

def superadmin_dashboard(request):
    return render(request, "main/superadmin.html")

def admin_dashboard(request):
    employee_id = request.session.get("employee_id")  # get logged-in employee ID
    branch_name = "Unknown"

    if employee_id:
        try:
            employee = Employee.objects.get(employee_id=employee_id)
            branch_name = employee.branch.name
            # employee_id is already known, but you can use employee.employee_id if needed
        except Employee.DoesNotExist:
            employee_id = "Unknown"

    return render(request, "main/admin.html", {
        "branch_name": branch_name,
        "employee_id": employee_id
    })

def manager_dashboard(request):
    employee_id = request.session.get("employee_id")  # get logged-in employee ID
    branch_name = "Unknown"

    if employee_id:
        try:
            employee = Employee.objects.get(employee_id=employee_id)
            branch_name = employee.branch.name
            # employee_id is already known, but you can use employee.employee_id if needed
        except Employee.DoesNotExist:
            employee_id = "Unknown"

    return render(request, "main/manager.html", {
        "branch_name": branch_name,
        "employee_id": employee_id
    })

def staff_dashboard(request):
    employee_id = request.session.get("employee_id")  # get logged-in employee ID
    branch_name = "Unknown"

    if employee_id:
        try:
            employee = Employee.objects.get(employee_id=employee_id)
            branch_name = employee.branch.name
            # employee_id is already known, but you can use employee.employee_id if needed
        except Employee.DoesNotExist:
            employee_id = "Unknown"

    return render(request, "main/staff.html", {
        "branch_name": branch_name,
        "employee_id": employee_id
    })