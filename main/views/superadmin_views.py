from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from main.models import Employee  # adjust if your model name/path is different

# DELETE EMPLOYEE FUNCTION
def delete_employee(request, employee_id):
    if request.method == 'POST':
        employee = get_object_or_404(Employee, pk=employee_id)
        employee.delete()
        messages.success(request, "Employee deleted successfully.")
    return redirect('superadmin_dashboard')  # change to your dashboard or list page name
