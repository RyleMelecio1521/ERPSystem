from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db import transaction
from ..models import Employee, Requisition, RequisitionItem, Item, Inventory, Branch

def create_requisition(request):
    if request.method != "POST":
        return redirect('staff_dashboard')

    employee_id = request.session.get('employee_id')
    if not employee_id:
        messages.error(request, "You must be logged in to create a requisition.")
        return redirect('login')

    employee = Employee.objects.filter(employee_id=employee_id).first()
    if not employee:
        messages.error(request, "Invalid session. Please login again.")
        return redirect('login')

    branch_id = request.POST.get('branch_id') or getattr(employee.branch, 'branch_id', None)
    try:
        branch = Branch.objects.get(branch_id=branch_id)
    except Branch.DoesNotExist:
        messages.error(request, "Invalid branch selected.")
        return redirect('staff_dashboard')

    remarks = request.POST.get('remarks', '').strip()
    item_ids = request.POST.getlist('item_id[]') or request.POST.getlist('item_id')
    quantities = request.POST.getlist('quantity[]') or request.POST.getlist('quantity')
    # basic length check
    if not item_ids or not quantities or len(item_ids) != len(quantities):
        messages.error(request, "Please add at least one item with quantity.")
        return redirect('staff_dashboard')

    # create requisition + items atomically
    try:
        with transaction.atomic():
            req = Requisition.objects.create(
                status='Pending',
                remarks=remarks or None,
                branch=branch,
                requested_by=employee
            )
            for item_id, qty in zip(item_ids, quantities):
                if not item_id:
                    continue
                item = Item.objects.filter(item_id=item_id).first()
                if not item:
                    continue
                try:
                    q = int(qty)
                except (TypeError, ValueError):
                    q = 0
                if q <= 0:
                    continue
                RequisitionItem.objects.create(
                    requisition=req,
                    item=item,
                    quantity_requested=q
                )
    except Exception as e:
        messages.error(request, f"Failed to create requisition: {e}")
        return redirect('staff_dashboard')

    messages.success(request, "Requisition submitted.")
    return redirect('my_requisitions')

def my_requisitions(request):
    employee_id = request.session.get('employee_id')
    if not employee_id:
        return redirect('login')
    employee = Employee.objects.filter(employee_id=employee_id).select_related('branch').first()
    my_reqs = Requisition.objects.filter(requested_by=employee).order_by('-created_at') if employee else Requisition.objects.none()
    # also provide summary counts used by staff template
    total_requests = my_reqs.count()
    pending_requests = my_reqs.filter(status='Pending').count()
    approved_requests = my_reqs.filter(status='Approved').count()
    # optional inventory snapshot for employee branch
    inventory = Inventory.objects.filter(branch=getattr(employee, 'branch', None)).select_related('item') if employee and employee.branch else []
    return render(request, 'main/staff.html', {
        'employee': employee,
        'branch_name': getattr(employee.branch, 'name', 'Unknown'),
        'my_requisitions': my_reqs,
        'requisitions': my_reqs[:6],  # show recent on dashboard area
        'total_requests': total_requests,
        'pending_requests': pending_requests,
        'approved_requests': approved_requests,
        'inventory': inventory,
        'branch_id': getattr(employee.branch, 'branch_id', None),
        # ensure the "my-requests" page shows when template is loaded via this view
    })

def requisition_detail(request, requisition_id):
    req = get_object_or_404(Requisition, requisition_id=requisition_id)
    items = req.items.select_related('item').all()
    return render(request, 'main/requisition_detail.html', {
        'requisition': req,
        'items': items,
    })
