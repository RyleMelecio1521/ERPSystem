from django.shortcuts import render, redirect
from django.http import JsonResponse
from ..models import Employee, Branch, Requisition, RequisitionItem, Supplier, PurchaseOrder, PurchaseOrderItem, Inventory
from django.contrib import messages
from django.db import models
from django.db.models import OuterRef, Subquery, IntegerField, Count
from django.utils import timezone
import json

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

    req_ids_param = request.GET.get('req_ids')
    if not req_ids_param:
        return JsonResponse({'error': 'No requisition IDs provided'}, status=400)

    try:
        employee = Employee.objects.get(employee_id=employee_id)
        req_ids = [rid.strip() for rid in req_ids_param.split(',') if rid.strip()]
        
        # Get all approved requisitions
        requisitions = Requisition.objects.filter(
            requisition_id__in=req_ids,
            status='Approved', 
            branch=employee.branch
        )

        if not requisitions.exists():
            return JsonResponse({'error': 'No approved requisitions found'}, status=404)

        # Group items by suppliers that can provide them
        supplier_groups = {}
        total_amount = 0
        total_items = 0
        
        for requisition in requisitions:
            for req_item in requisition.items.all():
                total_items += 1
                # Get stock on hand for this item in the current branch
                try:
                    inventory = Inventory.objects.get(item=req_item.item, branch=employee.branch)
                    stock_on_hand = inventory.stock_on_hand
                except Inventory.DoesNotExist:
                    stock_on_hand = 0
                
                # Find active supplier-items for this item
                supplier_items = req_item.item.supplier_items.filter(is_active=True)
                
                if not supplier_items.exists():
                    # If no specific suppliers, create a default group
                    default_supplier_id = 'no_supplier'
                    if default_supplier_id not in supplier_groups:
                        supplier_groups[default_supplier_id] = {
                            'supplier': {
                                'supplier_id': default_supplier_id,
                                'name': 'No Supplier Assigned',
                                'contact_person': 'N/A',
                                'email': 'N/A',
                                'phone_number': 'N/A',
                                'address': 'N/A'
                            },
                            'items': []
                        }
                    
                    unit_cost = float(req_item.item.unit_cost or 0)
                    item_total = (req_item.quantity_requested or 0) * unit_cost
                    total_amount += item_total
                    
                    supplier_groups[default_supplier_id]['items'].append({
                        'item': {
                            'name': req_item.item.name,
                            'unit': req_item.item.unit or 'units',
                            'item_id': req_item.item.item_id
                        },
                        'quantity_requested': req_item.quantity_requested or 0,
                        'unit_cost': unit_cost,
                        'item_total': item_total,
                        'requisition_id': requisition.requisition_id,
                        'stock_on_hand': stock_on_hand
                    })
                else:
                    for supplier_item in supplier_items:
                        supplier = supplier_item.supplier
                        # Use the supplier-specific unit cost if available, else fall back to item's base cost
                        unit_cost = float(supplier_item.unit_cost or req_item.item.unit_cost or 0)
                        item_total = (req_item.quantity_requested or 0) * unit_cost
                        total_amount += item_total
                        
                        if supplier.supplier_id not in supplier_groups:
                            supplier_groups[supplier.supplier_id] = {
                                'supplier': {
                                    'supplier_id': supplier.supplier_id,
                                    'name': supplier.name,
                                    'contact_person': supplier.contact_person or 'N/A',
                                    'email': supplier.email or 'N/A',
                                    'phone_number': supplier.phone_number or 'N/A',
                                    'address': supplier.address or 'N/A'
                                },
                                'items': []
                            }
                        
                        supplier_groups[supplier.supplier_id]['items'].append({
                            'item': {
                                'name': req_item.item.name,
                                'unit': req_item.item.unit or 'units',
                                'item_id': req_item.item.item_id
                            },
                            'quantity_requested': req_item.quantity_requested or 0,
                            'unit_cost': unit_cost,
                            'item_total': item_total,
                            'requisition_id': requisition.requisition_id,
                            'stock_on_hand': stock_on_hand
                        })

        return JsonResponse({
            'supplier_groups': supplier_groups,
            'total_amount': total_amount,
            'requisitions_count': len(requisitions),
            'total_items': total_items,
            'branch_name': employee.branch.name,
            'total_suppliers': len(supplier_groups)
        })

    except Exception as e:
        import traceback
        print(f"Error in get_requisition_items: {str(e)}")
        print(traceback.format_exc())
        return JsonResponse({'error': str(e)}, status=500)


def create_po(request):
    if request.method != 'POST':
        return redirect('purchase_order_dashboard')

    employee_id = request.session.get('employee_id')
    if not employee_id:
        return redirect('login')

    try:
        employee = Employee.objects.get(employee_id=employee_id)

        requisition_ids = request.POST.getlist('requisition_ids')
        expected_delivery_date = request.POST.get('expected_delivery_date')
        payment_terms = request.POST.get('payment_terms', '')
        delivery_address = request.POST.get('delivery_address', '')
        shipping_method = request.POST.get('shipping_method', '')
        po_notes = request.POST.get('po_notes', '')
        edited_items_json = request.POST.get('edited_items', '[]')

        # Parse edited items
        edited_items = json.loads(edited_items_json)

        if not requisition_ids:
            messages.error(request, 'Please select at least one requisition.')
            return redirect('purchase_order_dashboard')

        # Get all approved requisitions
        requisitions = Requisition.objects.filter(
            requisition_id__in=requisition_ids, 
            status='Approved', 
            branch=employee.branch
        )

        if not requisitions.exists():
            messages.error(request, 'No approved requisitions found.')
            return redirect('purchase_order_dashboard')

        # Create a mapping for edited items for quick lookup
        edited_items_map = {}
        for edited_item in edited_items:
            key = f"{edited_item['item_id']}_{edited_item['supplier_id']}_{edited_item['requisition_id']}"
            edited_items_map[key] = edited_item

        # Group items by suppliers that can provide them
        supplier_to_items = {}
        for requisition in requisitions:
            for req_item in requisition.items.all():
                # Find active supplier-items for this item
                supplier_items = req_item.item.supplier_items.filter(is_active=True)
                for supplier_item in supplier_items:
                    supplier = supplier_item.supplier
                    
                    # Check if this item was edited
                    key = f"{req_item.item.item_id}_{supplier.supplier_id}_{requisition.requisition_id}"
                    if key in edited_items_map:
                        # Use edited values
                        edited_item = edited_items_map[key]
                        quantity = edited_item['edited_quantity']
                        unit_cost = edited_item['edited_unit_cost']
                    else:
                        # Use original values
                        quantity = req_item.quantity_requested
                        unit_cost = supplier_item.unit_cost or req_item.item.unit_cost
                    
                    # Store tuple: (req_item, unit_cost, requisition, quantity)
                    supplier_to_items.setdefault(supplier, []).append((req_item, unit_cost, requisition, quantity))

        if not supplier_to_items:
            messages.error(request, 'No suppliers found for the items in these requisitions.')
            return redirect('purchase_order_dashboard')

        created_pos = []
        edit_notes = []
        
        for supplier, items_list in supplier_to_items.items():
            if not items_list:  # Skip if no items
                continue

            # Create Purchase Order for this supplier
            po = PurchaseOrder.objects.create(
                branch=employee.branch,
                supplier=supplier,
                created_by=employee,
                remarks=f"Auto-generated from {len(requisitions)} requisition(s)",
                status='Pending',
                expected_delivery_date=expected_delivery_date,
                payment_terms=payment_terms,
                delivery_address=delivery_address,
                shipping_method=shipping_method,
                po_notes=po_notes
            )

            # Create log entry for PO creation
            from ..models import POLog
            POLog.objects.create(
                purchase_order=po,
                action='Created',
                action_by=employee,
                description=f"Purchase order created from requisitions"
            )

            # Link all requisitions to this PO
            requisition_ids_str = ', '.join([f'Req#{req.requisition_id}' for req in set(r for _, _, r, _ in items_list)])
            po.remarks = f"Auto-generated from requisitions: {requisition_ids_str}"
            po.save()

            total_amount = 0
            po_edit_notes = []
            edited_items_count = 0
            
            for req_item, unit_cost, requisition, quantity in items_list:
                item_total = quantity * unit_cost
                po_item = PurchaseOrderItem.objects.create(
                    purchase_order=po,
                    item=req_item.item,
                    quantity_ordered=quantity,
                    unit_cost=unit_cost,
                    total_cost=item_total
                )
                total_amount += item_total
                
                # Track edits for this PO
                original_quantity = req_item.quantity_requested
                original_unit_cost = supplier_item.unit_cost or req_item.item.unit_cost
                
                if quantity != original_quantity or unit_cost != original_unit_cost:
                    edited_items_count += 1
                    edit_note = f"{req_item.item.name}: Qty {original_quantity}→{quantity}, Cost ${original_unit_cost}→${unit_cost}"
                    po_edit_notes.append(edit_note)

            # Add edit notes to PO remarks if any edits were made
            if po_edit_notes:
                po.po_notes = (po.po_notes + "\n\nEdits made:\n- " + "\n- ".join(po_edit_notes)) if po.po_notes else "Edits made:\n- " + "\n- ".join(po_edit_notes)
                po.save()
                edit_notes.extend(po_edit_notes)
                
                # Create log entry for edits
                POLog.objects.create(
                    purchase_order=po,
                    action='Edited',
                    action_by=employee,
                    description=f"Edited {edited_items_count} items during creation",
                    changes={'edited_items': edited_items_count, 'notes': po_edit_notes}
                )

            po.total_amount = total_amount
            po.save()
            created_pos.append(f'PO-{po.po_id} ({supplier.name}: ${total_amount:.2f})')

        if not created_pos:
            messages.error(request, 'Failed to create any purchase orders.')
            return redirect('purchase_order_dashboard')

        success_msg = f'Successfully created {len(created_pos)} purchase order(s) from {len(requisitions)} requisition(s): ' + ', '.join(created_pos)
        if edit_notes:
            success_msg += f" with {len(edit_notes)} item adjustment(s)"
        messages.success(request, success_msg)
        return redirect('purchase_order_dashboard')

    except Exception as e:
        messages.error(request, f'Error creating purchase orders: {str(e)}')
        return redirect('purchase_order_dashboard')