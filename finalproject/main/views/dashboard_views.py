import logging
from django.db import IntegrityError
from django.shortcuts import render, redirect
from ..models import Employee, Branch, Activity
from django.contrib import messages

logger = logging.getLogger(__name__)

def superadmin_dashboard(request):
    employee = None
    branch_name = "Unknown"
    role = None

    employee_id = request.session.get("employee_id")
    if employee_id:
        try:
            employee = Employee.objects.get(employee_id=employee_id)
            branch_name = employee.branch.name if employee.branch else "Unknown"
            role = employee.role
        except Employee.DoesNotExist:
            employee = None

    # Handle Create Employee form submitted on the superadmin page
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "").strip()
        first_name = request.POST.get("first_name", "").strip()
        last_name = request.POST.get("last_name", "").strip()
        email = request.POST.get("email", "").strip()
        role_post = request.POST.get("role", "").strip()
        branch_id = request.POST.get("branch")

        # basic validation
        if not (username and password and first_name and last_name and email and role_post and branch_id):
            messages.error(request, "Please fill all required fields and select a branch.")
            return redirect("superadmin_dashboard")

        if Employee.objects.filter(username=username).exists() or Employee.objects.filter(email=email).exists():
            messages.error(request, "Username or email already exists.")
            return redirect("superadmin_dashboard")

        # robust branch lookup (works with branch_id or pk)
        try:
            branch_lookup = int(branch_id)
        except (TypeError, ValueError):
            branch_lookup = None

        branch = None
        if branch_lookup is not None:
            branch = Branch.objects.filter(branch_id=branch_lookup).first()
        if not branch:
            messages.error(request, "Invalid branch selected.")
            return redirect("superadmin_dashboard")

        new_employee = Employee(
            username=username,
            first_name=first_name,
            last_name=last_name,
            email=email,
            role=role_post,
            branch=branch
        )
        # set hashed password using model helper
        new_employee.set_password(password)

        try:
            new_employee.full_clean()  # validate fields before saving
            new_employee.save()
        except IntegrityError as e:
            logger.exception("Integrity error when creating employee")
            messages.error(request, "Failed to create employee (duplicate or DB error).")
            return redirect("superadmin_dashboard")
        except Exception as e:
            logger.exception("Error when creating employee")
            messages.error(request, f"Failed to create employee: {str(e)}")
            return redirect("superadmin_dashboard")

        # record activity: who created this employee (if available)
        try:
            Activity.objects.create(
                actor_employee=employee if employee else None,
                verb="Created",
                description=f"Created employee {new_employee.first_name} {new_employee.last_name}"
            )
        except Exception:
            logger.exception("Failed to log activity for created employee")
            # don't break user flow if Activity logging fails

        messages.success(request, f"Employee {first_name} {last_name} created successfully!")
        return redirect("superadmin_dashboard")

    # GET: prepare data for template rendering
    branches = Branch.objects.all()
    employees = Employee.objects.select_related("branch").all()

    # counts for dashboard stats
    total_employees = employees.count()
    total_branches = branches.count()
    total_reports = 0  # no Report model in this app

    # role breakdown
    role_counts = {
        'SuperAdmin': employees.filter(role='SuperAdmin').count(),
        'Admin': employees.filter(role='Admin').count(),
        'Manager': employees.filter(role='Manager').count(),
        'Staff': employees.filter(role='Staff').count(),
    }

    # compute percentage per role (safe when total_employees is zero)
    role_percent = {}
    for k, v in role_counts.items():
        if total_employees:
            role_percent[k] = int(round((v / total_employees) * 100))
        else:
            role_percent[k] = 0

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
    })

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



def manage_users(request):
    branches = Branch.objects.all()
    employees = Employee.objects.select_related("branch").all()

    # determine actor (logged-in employee) for activity logging
    actor_employee = None
    employee_id = request.session.get("employee_id")
    if employee_id:
        actor_employee = Employee.objects.filter(employee_id=employee_id).first()

    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        first_name = request.POST.get("first_name")
        last_name = request.POST.get("last_name")
        email = request.POST.get("email")
        role = request.POST.get("role")
        branch_id = request.POST.get("branch")

        if not (username and password and first_name and last_name and email and role and branch_id):
            messages.error(request, "Please fill all required fields and select a branch.")
            return redirect("manage_users")

        if Employee.objects.filter(email=email).exists():
            messages.error(request, "An Employee with this email already exists.")
            return redirect("manage_users")
        
        # robust branch lookup
        try:
            branch_lookup = int(branch_id)
        except (TypeError, ValueError):
            branch_lookup = None
   
        branch = None
        if branch_lookup is not None:
            branch = Branch.objects.filter(branch_id=branch_lookup).first()
        if not branch:
            messages.error(request, "Invalid branch selected.")
            return redirect("manage_users")

        new_employee = Employee(
            username=username,
            first_name=first_name,
            last_name=last_name,
            email=email,
            role=role,
            branch=branch
        )
        new_employee.set_password(password)

        try:
            new_employee.full_clean()
            new_employee.save()

            # record activity
            try:
                Activity.objects.create(
                    actor_employee=actor_employee,
                    verb="Created",
                    description=f"Created employee {new_employee.first_name} {new_employee.last_name}"
                )
            except Exception:
                logger.exception("Failed to log activity for created employee")

            messages.success(request, f"Employee {first_name} {last_name} created successfully!")
        except IntegrityError:
            logger.exception("Integrity error when creating employee in manage_users")
            messages.error(request, "Failed to create employee (duplicate or DB error).")
        except Exception as e:
            logger.exception("Error when creating employee in manage_users")
            messages.error(request, f"Failed to create employee: {str(e)}")

        return redirect("manage_users")

    return render(request, "main/manage_users.html", {
        "employees": employees,
        "branches": branches,
    })