from django.shortcuts import render, redirect
from django.http import JsonResponse
from ..models import Employee, Branch, Requisition, RequisitionItem, Supplier, PurchaseOrder, PurchaseOrderItem
from django.contrib import messages
from django.db import models
from django.db.models import OuterRef, Subquery, IntegerField, Count
from django.utils import timezone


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
        top_suppliers = Supplier.objects.filter(is_active=True).annotate(
            order_count=models.Count('purchase_orders', filter=models.Q(purchase_orders__branch=branch), distinct=True)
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


def get_requisition_items(request):
    employee_id = request.session.get('employee_id')
    if not employee_id:
        return JsonResponse({'error': 'Not logged in'}, status=403)

    req_id = request.GET.get('req_id')
    if not req_id:
        return JsonResponse({'error': 'No requisition ID provided'}, status=400)

    try:
        employee = Employee.objects.get(employee_id=employee_id)
        requisition = Requisition.objects.get(
            requisition_id=req_id, 
            status='Approved', 
            branch=employee.branch
        )

        items_data = []
        total_quantity = 0
        total_amount = 0
        
        for req_item in requisition.items.all():
            quantity = req_item.quantity_requested or 0
            unit_cost = float(req_item.item.unit_cost or 0)
            item_total = quantity * unit_cost
            
            item_data = {
                'item': {
                    'name': req_item.item.name,
                    'unit': req_item.item.unit or 'units'
                },
                'quantity_requested': quantity,
                'unit_cost': unit_cost,
                'item_total': item_total
            }
            items_data.append(item_data)
            
            total_quantity += quantity
            total_amount += item_total

        return JsonResponse({
            'items': items_data,
            'total_quantity': total_quantity,
            'total_amount': total_amount,
            'requisition_id': requisition.requisition_id,
            'branch_name': requisition.branch.name
        })

    except Requisition.DoesNotExist:
        return JsonResponse({'error': 'Requisition not found or not approved'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


def create_po(request):
    if request.method != 'POST':
        return redirect('purchase_order_dashboard')

    employee_id = request.session.get('employee_id')
    if not employee_id:
        return redirect('login')

    try:
        employee = Employee.objects.get(employee_id=employee_id)

        requisition_id = request.POST.get('requisition_id')
        expected_date = request.POST.get('expected_date')
        notes = request.POST.get('notes', '')

        requisition = Requisition.objects.get(requisition_id=requisition_id, status='Approved', branch=employee.branch)

        # Group items by suppliers that can provide them
        supplier_to_items = {}
        for req_item in requisition.items.all():
            # Find active supplier-items for this item
            supplier_items = req_item.item.supplier_items.filter(is_active=True)
            for supplier_item in supplier_items:
                supplier = supplier_item.supplier
                # Use the supplier-specific unit cost if available, else fall back to item's base cost
                unit_cost = supplier_item.unit_cost or req_item.item.unit_cost
                # Store tuple: (req_item, unit_cost)
                supplier_to_items.setdefault(supplier, []).append((req_item, unit_cost))

        if not supplier_to_items:
            messages.error(request, 'No suppliers found for the items in this requisition.')
            return redirect('purchase_order_dashboard')

        created_pos = []
        for supplier, items_list in supplier_to_items.items():
            if not items_list:  # Skip if no items
                continue

            # Create Purchase Order for this supplier
            po_notes = f"{notes}\n\n[{supplier.name.upper()} ORDER - Items: {', '.join([req_item.item.name for req_item, _ in items_list])}]"
            po = PurchaseOrder.objects.create(
                branch=employee.branch,
                supplier=supplier,
                requisition=requisition,
                created_by=employee,
                remarks=po_notes,
                status='Pending',
                # Note: expected_date would be stored in a custom field if needed - for now, using remarks
            )

            total_amount = 0
            for req_item, unit_cost in items_list:
                po_item = PurchaseOrderItem.objects.create(
                    purchase_order=po,
                    item=req_item.item,
                    quantity_ordered=req_item.quantity_requested,
                    unit_cost=unit_cost,
                    total_cost=req_item.quantity_requested * unit_cost
                )
                total_amount += po_item.total_cost

            po.total_amount = total_amount
            po.save()
            created_pos.append(f'PO-{po.po_id} ({supplier.name}: ${total_amount})')

        if not created_pos:
            messages.error(request, 'Failed to create any purchase orders.')
            return redirect('purchase_order_dashboard')

        success_msg = f'Successfully created {len(created_pos)} purchase order(s): ' + ', '.join(created_pos)
        messages.success(request, success_msg)
        return redirect('purchase_order_dashboard')

    except Exception as e:
        messages.error(request, f'Error creating purchase orders: {str(e)}')
        return redirect('purchase_order_dashboard')
