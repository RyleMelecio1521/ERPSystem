import logging
from django.db import IntegrityError
from django.shortcuts import render, redirect, get_object_or_404
from ..models import Employee, Branch, Activity, Category, Item, Inventory, Requisition, RequisitionItem, Supplier, SupplierItem, StockOverrideRequest, PurchaseOrder, PurchaseOrderItem
from django.contrib import messages
from django.db import models
from django.utils import timezone

logger = logging.getLogger(__name__)

def superadmin_dashboard(request):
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

    # Handle POST
    if request.method == "POST":
        action = request.POST.get("action")  # "approve" or "reject"

        # REQUISITION APPROVAL
        requisition_id = request.POST.get("requisition_id")
        if requisition_id:
            requisition = get_object_or_404(Requisition, requisition_id=requisition_id)

            if action == "approve":
                requisition.status = "Approved"
            elif action == "reject":
                requisition.status = "Rejected"

            requisition.approved_by = employee
            requisition.approved_at = timezone.now()
            requisition.save()

            messages.success(request, f"Requisition #{requisition_id} {action}d successfully!")
            return redirect("superadmin_dashboard")

        # ITEM APPROVAL
        item_id = request.POST.get("item_id")
        if item_id:
            item = get_object_or_404(Item, pk=item_id)
            if action == "approve":
                item.status = "Approved"
                item.is_active = True
            elif action == "reject":
                item.status = "Rejected"
            item.save()
            messages.success(request, f"Item '{item.name}' has been {action}d successfully.")
            return redirect("superadmin_dashboard")

        # STOCK OVERRIDE APPROVAL
        override_id = request.POST.get("override_id")
        if override_id:
            override = get_object_or_404(StockOverrideRequest, pk=override_id)
            if action == "approve":
                override.status = "Approved"
                override.inventory.stock_on_hand = override.new_quantity
                override.inventory.save()
            elif action == "reject":
                override.status = "Rejected"
            override.save()
            messages.success(request, f"Stock override for '{override.inventory.item.name}' has been {action}d.")
            return redirect("superadmin_dashboard")

        # EMPLOYEE CREATION
        if "username" in request.POST:
            username = request.POST.get("username", "").strip()
            password = request.POST.get("password", "").strip()
            first_name = request.POST.get("first_name", "").strip()
            last_name = request.POST.get("last_name", "").strip()
            email = request.POST.get("email", "").strip()
            role_post = request.POST.get("role", "").strip()
            branch_id = request.POST.get("branch")
            department_post = request.POST.get("department", "").strip()

            # Validation
            if not (username and password and first_name and last_name and email and role_post and branch_id and department_post):
                messages.error(request, "Please fill all required fields.")
                return redirect("superadmin_dashboard")

            if Employee.objects.filter(username=username).exists() or Employee.objects.filter(email=email).exists():
                messages.error(request, "Username or email already exists.")
                return redirect("superadmin_dashboard")

            branch = Branch.objects.filter(branch_id=branch_id).first()
            if not branch:
                messages.error(request, "Invalid branch selected.")
                return redirect("superadmin_dashboard")

            new_employee = Employee(
                username=username,
                first_name=first_name,
                last_name=last_name,
                email=email,
                role=role_post,
                branch=branch,
                department=department_post
            )
            new_employee.set_password(password)
            try:
                new_employee.full_clean()
                new_employee.save()
            except Exception as e:
                messages.error(request, f"Failed to create employee: {str(e)}")
                return redirect("superadmin_dashboard")

            # Log activity
            try:
                Activity.objects.create(
                    actor_employee=employee if employee else None,
                    verb="Created",
                    description=f"Created employee {first_name} {last_name}"
                )
            except Exception:
                pass

            messages.success(request, f"Employee {first_name} {last_name} created successfully!")
            return redirect("superadmin_dashboard")

    # DASHBOARD DATA
    pending_items = Item.objects.filter(status="Pending")
    pending_overrides = StockOverrideRequest.objects.filter(status='Pending').select_related('inventory', 'requested_by')

    # ✅ NEW: Pending requisition
    pending_requisition = (
    Requisition.objects.filter(status="Pending", is_deleted=False)
        .select_related("requested_by", "branch", "approved_by", "deleted_by")
        .prefetch_related("items__item")   # <-- LOAD REQUISITION ITEMS
    )

    pending_approvals = {
        "items": pending_items,
        "overrides": pending_overrides,
        "requisition": pending_requisition,   # ⬅ Added!
    }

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
        "pending_approvals": pending_approvals,
        "department_choices": DEPARTMENT_CHOICES,
        "logs": logs,
    })


def manager_dashboard(request):
    employee_id = request.session.get('employee_id')
    if not employee_id:
        return redirect('login')
    
    try:
        employee = Employee.objects.get(employee_id=employee_id)
        
        # Get requisitions for manager's branch that are not deleted
        all_requisitions = Requisition.objects.filter(
            branch=employee.branch, 
            is_deleted=False
        ).select_related('requested_by', 'branch').prefetch_related('items__item')
        
        # Calculate stats
        pending_reviews = all_requisitions.filter(status='Pending')
        approved_reviews = all_requisitions.filter(status='Approved')
        processing_reviews = all_requisitions.filter(status='Processing')
        denied_reviews = all_requisitions.filter(status='Rejected')
        
        # Include deleted requisitions in logs
        requisition_logs = Requisition.objects.filter(
            branch=employee.branch
        ).exclude(
            is_deleted=False, 
            status='Pending'
        ).select_related('requested_by', 'approved_by', 'deleted_by').order_by('-created_at')
        
        context = {
            'employee': employee,
            'all_requisitions': all_requisitions,
            'pending_reviews': pending_reviews,
            'approved_reviews': approved_reviews,
            'processing_reviews': processing_reviews,
            'denied_reviews': denied_reviews,
            'requisition_logs': requisition_logs,
            'pending_requests': pending_reviews.count(),
            'approved_this_month': approved_reviews.filter(
                approved_at__month=timezone.now().month,
                approved_at__year=timezone.now().year
            ).count(),
        }
        
        return render(request, 'main/manager.html', context)
        
    except Employee.DoesNotExist:
        messages.error(request, 'Employee not found.')
        return redirect('login')

def staff_dashboard(request):
    employee_id = request.session.get("employee_id")
    branch_name = "Unknown"

    if employee_id:
        try:
            employee = Employee.objects.get(employee_id=employee_id)
            branch_name = employee.branch.name
            
            # ✅ ADD THESE LINES: Get items and categories for requisition form
            items = Item.objects.filter(
                models.Q(status='Approved') | 
                models.Q(is_active=True)
             ).distinct()
            categories = Category.objects.all()
            
            # ✅ Get requisition statistics for the dashboard
            total_requests = Requisition.objects.filter(requested_by=employee).count()
            pending_requests = Requisition.objects.filter(requested_by=employee, status='Pending').count()
            approved_requests = Requisition.objects.filter(requested_by=employee, status='Approved').count()
            
            # ✅ Get recent requisitions
            requisitions = Requisition.objects.filter(requested_by=employee).order_by('-created_at')[:5]
            
            # ✅ Get branch inventory
            inventory = Inventory.objects.filter(branch=employee.branch).select_related('item')[:10]
            
            # ✅ Get all requisitions for "My Requests" page
            my_requisitions = Requisition.objects.filter(requested_by=employee).order_by('-created_at')
            
        except Employee.DoesNotExist:
            employee_id = "Unknown"
            # Set defaults if employee not found
            items = Item.objects.none()
            categories = Category.objects.none()
            total_requests = 0
            pending_requests = 0
            approved_requests = 0
            requisitions = []
            inventory = []
            my_requisitions = []
            employee = None
    else:
        # Set defaults if no employee_id in session
        items = Item.objects.none()
        categories = Category.objects.none()
        total_requests = 0
        pending_requests = 0
        approved_requests = 0
        requisitions = []
        inventory = []
        my_requisitions = []
        employee = None

    return render(request, "main/staff.html", {
        "branch_name": branch_name,
        "employee_id": employee_id,
        "role": employee.role if employee else "Unknown",
        "employee": employee,
        # ✅ ADD THESE CONTEXT VARIABLES:
        "items": items,
        "categories": categories,
        "total_requests": total_requests,
        "pending_requests": pending_requests,
        "approved_requests": approved_requests,
        "requisitions": requisitions,
        "inventory": inventory,
        "my_requisitions": my_requisitions,
        "branch_id": employee.branch.branch_id if employee else None,
    })

def inventory_dashboard(request):
    employee_id = request.session.get("employee_id")
    branch = None
    employee = None
    branch_name = "Unknown"

    if employee_id:
        try:
            employee = Employee.objects.get(employee_id=employee_id)
            branch = employee.branch
            branch_name = branch.name
        except Employee.DoesNotExist:
            employee_id = "Unknown"

    categories = Category.objects.all()
    suppliers = Supplier.objects.filter(is_active=True)

    # ------------------------------------------------
    # ALWAYS DEFINE THESE FIRST (FIX)
    # ------------------------------------------------
    total_items = Item.objects.filter(status="Approved").count()

    low_stock = Inventory.objects.filter(
        stock_on_hand__lte=10,
        item__status="Approved"
    ).count()

    pending_deliveries = 0
    # ------------------------------------------------

    # Handle POST
    if request.method == "POST":
        item_name = request.POST.get("item_name")
        quantity_on_hand = request.POST.get("quantity")
        unit_of_measure = request.POST.get("unit_of_measure")
        unit_cost = request.POST.get("unit_cost")
        description = request.POST.get("description")
        category_id = request.POST.get("category")
        supplier_ids = request.POST.getlist("suppliers")

        try:
            category = Category.objects.get(pk=category_id)

            item = Item.objects.create(
                name=item_name,
                description=description,
                unit=unit_of_measure,
                unit_cost=unit_cost,
                category=category,
                status='Pending',
                is_active=False
            )

            Inventory.objects.create(
                item=item,
                branch=branch,
                quantity=int(quantity_on_hand),
                stock_on_hand=int(quantity_on_hand)
            )

            for sid in supplier_ids:
                supplier = Supplier.objects.get(pk=sid)
                SupplierItem.objects.create(
                    supplier=supplier,
                    item=item,
                    unit_cost=unit_cost,
                    lead_time_days=0,
                    is_active=True
                )

            messages.success(request, "Item submitted for approval.")
            return redirect("inventory_dashboard")

        except Exception as e:
            messages.error(request, f"Error: {str(e)}")

    # GET INVENTORY DATA
    inventories = Inventory.objects.filter(
        item__status="Approved"
    ).select_related("item", "branch")

    search_name = request.GET.get("search_name")
    search_unit = request.GET.get("search_unit")
    search_id = request.GET.get("search_id")

    if search_name:
        inventories = inventories.filter(item__name__icontains=search_name)
    if search_unit:
        inventories = inventories.filter(item__unit__icontains=search_unit)
    if search_id:
        inventories = inventories.filter(item__item_id=search_id)

    return render(request, "main/inventory.html", {
        "branch_name": branch_name,
        "employee_id": employee_id,
        "categories": categories,
        "suppliers": suppliers,
        "inventories": inventories,
        "employee": employee,

        # Stats (now always defined)
        "total_items": total_items,
        "low_stock": low_stock,
        "pending_deliveries": pending_deliveries,
    })

def purchase_order_dashboard(request):
    employee_id = request.session.get("employee_id")
    if not employee_id:
        return redirect('login')

    try:
        employee = Employee.objects.get(employee_id=employee_id)
        branch = employee.branch

        # Active orders (Pending and Ordered)
        active_orders = PurchaseOrder.objects.filter(branch=branch, status__in=['Pending', 'Ordered']).count()

        # Total suppliers
        total_suppliers = Supplier.objects.filter(is_active=True).count()

        # Orders this month
        from django.utils import timezone
        current_month = timezone.now().month
        current_year = timezone.now().year
        orders_this_month = PurchaseOrder.objects.filter(
            branch=branch,
            created_at__month=current_month,
            created_at__year=current_year
        ).count()

        # Recent purchase orders
        recent_pos = PurchaseOrder.objects.filter(branch=branch).select_related('supplier').order_by('-created_at')[:5]

        # Top suppliers (by number of orders)
        from django.db.models import Count
        top_suppliers = Supplier.objects.filter(is_active=True).annotate(
            order_count=models.Subquery(
                PurchaseOrder.objects.filter(
                    supplier=models.OuterRef('pk'),
                    branch=branch
                ).aggregate(order_count=models.Count('po_id'))['order_count'],
                output_field=models.IntegerField()
            )
        ).filter(order_count__gt=0).order_by('-order_count')[:6]

        # All purchase orders created by this employee
        purchase_orders = PurchaseOrder.objects.filter(created_by=employee).select_related('supplier').order_by('-created_at')

        # Suppliers (for create PO form)
        suppliers = Supplier.objects.filter(is_active=True)

        # Approved requisitions for create PO
        approved_requisitions = Requisition.objects.filter(status='Approved', branch=branch).order_by('-created_at')

        context = {
            'employee': employee,
            'branch_name': branch.name,
            'employee_id': employee_id,
            'role': employee.role,
            'active_orders': active_orders,
            'total_suppliers': total_suppliers,
            'orders_this_month': orders_this_month,
            'recent_pos': recent_pos,
            'top_suppliers': top_suppliers,
            'purchase_orders': purchase_orders,
            'suppliers': suppliers,
            'approved_requisitions': approved_requisitions,
        }

        return render(request, 'main/PO.html', context)

    except Employee.DoesNotExist:
        return redirect('login')

#-------------------------------MOVE TO INVENTORY OFFICER DASHBOARD LATER----------------------------#
def override_stock(request):
    employee_id = request.session.get("employee_id")
    employee = Employee.objects.get(employee_id=employee_id) if employee_id else None

    if request.method == "POST":
        inventory_id = request.POST.get("inventory_id")
        new_quantity = request.POST.get("new_quantity")

        inventory = get_object_or_404(Inventory, inventory_id=inventory_id)

        # Instead of saving directly, create a pending request
        StockOverrideRequest.objects.create(
            inventory=inventory,
            requested_by=employee,
            new_quantity=int(new_quantity),
            status='Pending'
        )

        messages.success(request, f"Stock override request for {inventory.item.name} submitted for approval.")
        return redirect('inventory_dashboard')

#-------------------------------SUPERADMIN DASHBOARD LATER----------------------------#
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