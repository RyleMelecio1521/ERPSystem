import logging
from django.db import IntegrityError
from django.shortcuts import render, redirect, get_object_or_404
from ..models import Employee, Branch, Activity, Category, Item, Inventory
from django.contrib import messages

logger = logging.getLogger(__name__)

def superadmin_dashboard(request):
    employee = None
    branch_name = "Unknown"
    role = None

    # ✅ Get logged-in employee from session
    employee_id = request.session.get("employee_id")
    if employee_id:
        try:
            employee = Employee.objects.get(employee_id=employee_id)
            branch_name = employee.branch.name if employee.branch else "Unknown"
            role = employee.role
        except Employee.DoesNotExist:
            employee = None

    # ✅ Handle item approval/rejection (POST)
    if request.method == "POST" and "action" in request.POST:
        item_id = request.POST.get("item_id")
        action = request.POST.get("action")
        item = get_object_or_404(Item, pk=item_id)

        if action == "approve":
            item.status = "Approved"
        elif action == "reject":
            item.status = "Rejected"
        item.save()

        messages.success(request, f"Item '{item.name}' has been {action}d successfully.")
        return redirect("superadmin_dashboard")

    # ✅ Handle Create Employee form
    elif request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "").strip()
        first_name = request.POST.get("first_name", "").strip()
        last_name = request.POST.get("last_name", "").strip()
        email = request.POST.get("email", "").strip()
        role_post = request.POST.get("role", "").strip()
        branch_id = request.POST.get("branch")

        # Validation
        if not (username and password and first_name and last_name and email and role_post and branch_id):
            messages.error(request, "Please fill all required fields and select a branch.")
            return redirect("superadmin_dashboard")

        if Employee.objects.filter(username=username).exists() or Employee.objects.filter(email=email).exists():
            messages.error(request, "Username or email already exists.")
            return redirect("superadmin_dashboard")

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
        new_employee.set_password(password)

        try:
            new_employee.full_clean()
            new_employee.save()
        except IntegrityError:
            logger.exception("Integrity error when creating employee")
            messages.error(request, "Failed to create employee (duplicate or DB error).")
            return redirect("superadmin_dashboard")
        except Exception as e:
            logger.exception("Error when creating employee")
            messages.error(request, f"Failed to create employee: {str(e)}")
            return redirect("superadmin_dashboard")

        # Log activity
        try:
            Activity.objects.create(
                actor_employee=employee if employee else None,
                verb="Created",
                description=f"Created employee {new_employee.first_name} {new_employee.last_name}"
            )
        except Exception:
            logger.exception("Failed to log activity for created employee")

        messages.success(request, f"Employee {first_name} {last_name} created successfully!")
        return redirect("superadmin_dashboard")

    # ✅ Get pending items (for approval)
    pending_items = Item.objects.filter(status="Pending")

    # ✅ Dashboard data
    branches = Branch.objects.all()
    employees = Employee.objects.select_related("branch").all()
    total_employees = employees.count()
    total_branches = branches.count()
    total_reports = 0  # placeholder for report model if you add one later

    # ✅ Role breakdown
    role_counts = {
        'SuperAdmin': employees.filter(role='SuperAdmin').count(),
        'Admin': employees.filter(role='Admin').count(),
        'Manager': employees.filter(role='Manager').count(),
        'Staff': employees.filter(role='Staff').count(),
    }

    role_percent = {}
    for k, v in role_counts.items():
        role_percent[k] = int(round((v / total_employees) * 100)) if total_employees else 0

    # ✅ Render the template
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
        "pending_items": pending_items,  # pass pending items to template
    })


def manager_dashboard(request):
    employee_id = request.session.get("employee_id")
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

def inventory_dashboard(request):
    employee_id = request.session.get("employee_id")
    branch_name = "Unknown"
    branch = None

    # ✅ Get employee and branch info
    if employee_id:
        try:
            employee = Employee.objects.get(employee_id=employee_id)
            branch = employee.branch
            branch_name = branch.name
        except Employee.DoesNotExist:
            employee_id = "Unknown"

    categories = Category.objects.all()

    # ✅ Handle form submission (POST)
    if request.method == "POST":
        item_name = request.POST.get("item_name")
        quantity = request.POST.get("quantity")
        unit_of_measure = request.POST.get("unit_of_measure")
        unit_cost = request.POST.get("unit_cost")
        description = request.POST.get("description")
        category_id = request.POST.get("category")

        try:
            category = Category.objects.get(pk=category_id)

            # ✅ Create the item as Pending approval
            item = Item.objects.create(
                name=item_name,
                description=description,
                unit=unit_of_measure,
                unit_cost=unit_cost,
                category=category,
                status='Pending',     # 🔹 New line
                is_active=False       # 🔹 Item disabled until approved
            )

            # ✅ Create inventory record (quantity 0 until approved)
            Inventory.objects.create(
                item=item,
                branch=branch,
                quantity=0            # Quantity stays 0 until approval
            )

            messages.success(request, "✅ Item submitted for approval. Waiting for Super Admin confirmation.")
            return redirect("inventory_dashboard")

        except Category.DoesNotExist:
            messages.error(request, "❌ Selected category not found.")
        except Exception as e:
            messages.error(request, f"❌ Error: {str(e)}")

    inventories = Inventory.objects.filter(item__status='Approved').select_related('item', 'branch')
    # ✅ Render page
    return render(request, "main/inventory.html", {
        "branch_name": branch_name,
        "employee_id": employee_id,
        "categories": categories,
        "inventories": inventories,
    })

def override_stock(request):
    if request.method == "POST":
        inventory_id = request.POST.get("inventory_id")
        new_quantity = request.POST.get("new_quantity")

        # ✅ Use the correct field name
        inventory = get_object_or_404(Inventory, inventory_id=inventory_id)
        inventory.quantity = new_quantity
        inventory.save()

        messages.success(request, f"Stock for {inventory.item.name} updated successfully.")
        return redirect('inventory_dashboard')



def manage_users(request):
    branches = Branch.objects.all()
    employees = Employee.objects.select_related("branch").all()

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