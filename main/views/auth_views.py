from django.shortcuts import render, redirect
from django.contrib import messages
from ..models import Employee, Branch

def login_view(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        try:
            employee = Employee.objects.get(username=username)
        except Employee.DoesNotExist:
            messages.error(request, "Invalid username or password")
            return redirect("login")

        if employee.check_password(password):
            request.session["employee_id"] = employee.employee_id
            request.session["role"] = employee.role

            if employee.role == "SuperAdmin":
                return redirect("superadmin_dashboard")
            
            elif employee.role == "Manager":
                return redirect("manager_dashboard")
            
            elif employee.role == "Inventory_officer":
                return redirect("inventory_dashboard")
            
            elif employee.role == "Staff":
                return redirect("staff_dashboard")
            
            elif employee.role == "Purchase_officer":
                return redirect("purchase_order_dashboard")
            
            elif employee.role == "Admin":
                return redirect("admin_dashboard") 
        else:
            messages.error(request, "Invalid username or password")
            return redirect("login")

    return render(request, "main/login.html")


def register_view(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        first_name = request.POST.get("first_name")
        last_name = request.POST.get("last_name")
        email = request.POST.get("email")
        role = request.POST.get("role")
        branch_id = request.POST.get("branch")

        if Employee.objects.filter(username=username).exists():
            messages.error(request, "Username already taken")
            return redirect("register")

        if Employee.objects.filter(email=email).exists():
            messages.error(request, "Email already registered")
            return redirect("register")

        try:
            branch = Branch.objects.get(branch_id=branch_id)
        except Branch.DoesNotExist:
            messages.error(request, "Invalid branch selected")
            return redirect("register")

        employee = Employee(
            username=username,
            first_name=first_name,
            last_name=last_name,
            email=email,
            role=role,
            branch=branch,
        )
        employee.set_password(password)
        employee.save()

        messages.success(request, "Account created successfully! Please login.")
        return redirect("login")

    branches = Branch.objects.all()
    roles = Employee.ROLE_CHOICES
    return render(request, "main/register.html", {"branches": branches, "roles": roles})
