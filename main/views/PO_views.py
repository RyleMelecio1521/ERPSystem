from django.shortcuts import render, redirect
from django.http import HttpResponse, Http404
from django.shortcuts import get_object_or_404
from django.http import JsonResponse
from ..models import Employee, Branch, Requisition, RequisitionItem, Supplier, PurchaseOrder, PurchaseOrderItem, Inventory, POLog, PurchaseOrderPDF, SupplierItem
from .dashboard_views import generate_po_pdf
from django.contrib import messages
from django.db import models
from django.db.models import OuterRef, Subquery, IntegerField, Count
from django.utils import timezone
import json
import traceback


def get_requisition_items(request):
    """Fetch requisition items grouped by supplier with correct unit costs."""
    employee_id = request.session.get('employee_id')
    if not employee_id:
        return JsonResponse({'error': 'Not logged in'}, status=403)

    req_ids_param = request.GET.get('req_ids')
    if not req_ids_param:
        return JsonResponse({'error': 'No requisition IDs provided'}, status=400)

    try:
        employee = Employee.objects.get(employee_id=employee_id)
        req_ids = [rid.strip() for rid in req_ids_param.split(',') if rid.strip()]

        # Get all approved requisitions for this branch
        requisitions = Requisition.objects.filter(
            requisition_id__in=req_ids,
            status='Approved',
            branch=employee.branch
        )

        if not requisitions.exists():
            return JsonResponse({'error': 'No approved requisitions found'}, status=404)

        supplier_groups = {}
        total_amount = 0
        total_items = 0

        for requisition in requisitions:
            for req_item in requisition.items.all():
                total_items += 1

                # Determine supplier
                if req_item.supplier:
                    supplier = req_item.supplier
                    supplier_item = SupplierItem.objects.filter(
                        item=req_item.item, supplier=supplier, is_active=True
                    ).first()
                    unit_cost = float(supplier_item.unit_cost or req_item.item.unit_cost or 0) if supplier_item else float(req_item.item.unit_cost or 0)
                    supplier_id = supplier.supplier_id
                    supplier_name = supplier.name
                else:
                    # Fallback to first active supplier
                    supplier_item = SupplierItem.objects.filter(item=req_item.item, is_active=True).first()
                    if supplier_item:
                        supplier = supplier_item.supplier
                        unit_cost = float(supplier_item.unit_cost or req_item.item.unit_cost or 0)
                        supplier_id = supplier.supplier_id
                        supplier_name = supplier.name
                    else:
                        supplier = None
                        unit_cost = float(req_item.item.unit_cost or 0)
                        supplier_id = 'no_supplier'
                        supplier_name = 'No Supplier Assigned'

                # Get stock on hand for this item in the branch
                inventory = Inventory.objects.filter(item=req_item.item, branch=employee.branch).first()
                stock_on_hand = inventory.stock_on_hand if inventory else 0

                # Initialize supplier group if needed
                if supplier_id not in supplier_groups:
                    supplier_groups[supplier_id] = {
                        'supplier': {
                            'supplier_id': supplier_id,
                            'name': supplier_name,
                            'contact_person': getattr(supplier, 'contact_person', 'N/A') if supplier else 'N/A',
                            'email': getattr(supplier, 'email', 'N/A') if supplier else 'N/A',
                            'phone_number': getattr(supplier, 'phone_number', 'N/A') if supplier else 'N/A',
                            'address': getattr(supplier, 'address', 'N/A') if supplier else 'N/A'
                        },
                        'items': [],
                        'subtotal': 0
                    }

                item_total = (req_item.quantity_requested or 0) * unit_cost
                total_amount += item_total
                supplier_groups[supplier_id]['subtotal'] += item_total

                supplier_groups[supplier_id]['items'].append({
                    'item': {
                        'name': req_item.item.name,
                        'unit': req_item.item.unit or 'units',
                        'item_id': req_item.item.item_id
                    },
                    'quantity_requested': req_item.quantity_requested or 0,
                    'unit_cost': unit_cost,
                    'item_total': item_total,
                    'requisition_id': requisition.requisition_id,
                    'stock_on_hand': stock_on_hand,
                    'remarks': req_item.remarks or ''
                })

        return JsonResponse({
            'supplier_groups': supplier_groups,
            'total_amount': total_amount,
            'requisitions_count': len(requisitions),
            'total_items': total_items,
            'branch_name': employee.branch.name,
            'total_suppliers': len(supplier_groups)
        })

    except Employee.DoesNotExist:
        return JsonResponse({'error': 'Employee not found'}, status=403)
    except Exception as e:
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
            messages.error(request, 'No approved requisitions found')
            return redirect('purchase_order_dashboard')

        print(f"[DEBUG] Employee: {employee.employee_id} | Branch: {employee.branch.name}")
        print(f"[DEBUG] Processing Requisitions: {requisition_ids}")

        # Create a mapping for edited items
        edited_items_map = {}
        for edited_item in edited_items:
            key = f"{edited_item['item_id']}_{edited_item['supplier_id']}_{edited_item['requisition_id']}"
            edited_items_map[key] = edited_item

        # Group items by the supplier assigned in requisition
        supplier_to_items = {}
        for requisition in requisitions:
            print(f"[DEBUG] Processing Requisition ID: {requisition.requisition_id}")
            for req_item in requisition.items.all():
                print(f"    [DEBUG] Item: {req_item.item.name} | Qty Requested: {req_item.quantity_requested}")

                # Use only the supplier assigned in the requisition item
                if req_item.supplier:
                    supplier = req_item.supplier
                    supplier_item = SupplierItem.objects.filter(item=req_item.item, supplier=supplier, is_active=True).first()
                    unit_cost_default = float(supplier_item.unit_cost or req_item.item.unit_cost or 0) if supplier_item else float(req_item.item.unit_cost or 0)
                    supplier_id = supplier.supplier_id
                else:
                    # Fallback to first active supplier if none assigned
                    supplier_item = SupplierItem.objects.filter(item=req_item.item, is_active=True).first()
                    if supplier_item:
                        supplier = supplier_item.supplier
                        unit_cost_default = float(supplier_item.unit_cost or req_item.item.unit_cost or 0)
                        supplier_id = supplier.supplier_id
                    else:
                        supplier = None
                        unit_cost_default = float(req_item.item.unit_cost or 0)
                        supplier_id = 'no_supplier'

                key = f"{req_item.item.item_id}_{supplier_id}_{requisition.requisition_id}"
                if key in edited_items_map:
                    edited_item = edited_items_map[key]
                    quantity = edited_item['edited_quantity']
                    unit_cost = edited_item['edited_unit_cost']
                    print(f"        [DEBUG] Using edited values - Qty: {quantity}, Unit Cost: {unit_cost}")
                else:
                    quantity = req_item.quantity_requested
                    unit_cost = unit_cost_default
                    print(f"        [DEBUG] Using original values - Qty: {quantity}, Unit Cost: {unit_cost}")

                # Store BOTH the original and edited values in the tuple
                supplier_to_items.setdefault(supplier, []).append((
                    req_item,           # The requisition item
                    unit_cost,          # The FINAL unit cost (edited or original)
                    requisition,        # The requisition
                    quantity,           # The FINAL quantity (edited or original)
                    unit_cost_default   # The ORIGINAL unit cost (for comparison)
                ))

        if not supplier_to_items:
            messages.error(request, 'No suppliers found for the items in these requisitions.')
            return redirect('purchase_order_dashboard')

        created_pos = []
        edit_notes = []

        # Create POs per supplier
        for supplier, items_list in supplier_to_items.items():
            if not items_list:
                continue

            # Get all unique requisitions for this supplier group
            supplier_requisitions = list(set([req for _, _, req, _, _ in items_list]))
            
            # Create the PO: prefer storing the human-readable context in po_notes
            po = PurchaseOrder.objects.create(
                branch=employee.branch,
                supplier=supplier,
                created_by=employee,
                status='Pending',
                expected_delivery_date=expected_delivery_date,
                payment_terms=payment_terms,
                delivery_address=delivery_address,
                shipping_method=shipping_method,
                po_notes=po_notes or ""
            )

            # LINK ALL REQUISITIONS TO THIS PO
            po.requisitions.add(*supplier_requisitions)

            # Build the "From Requisitions: Req#, Req#" note and append to po_notes
            requisition_ids_str = ', '.join([f'Req#{req.requisition_id}' for req in supplier_requisitions])
            from_reqs_note = f"From Requisitions: {requisition_ids_str}"
            if po.po_notes:
                po.po_notes = f"{po.po_notes}\n{from_reqs_note}"
            else:
                po.po_notes = from_reqs_note

            # Optional: keep legacy 'remarks' in sync (safe for older code)
            po.remarks = from_reqs_note

            po.save()
            print(f"[DEBUG] Created PO: ID={po.po_id}, Supplier={supplier.name}, Linked to {len(supplier_requisitions)} requisitions")

            POLog.objects.create(
                purchase_order=po,
                action='Created',
                action_by=employee,
                description=f"Purchase order created from {len(supplier_requisitions)} requisition(s)"
            )

            total_amount = 0
            po_edit_notes = []
            edited_items_count = 0

            for req_item, final_unit_cost, requisition, final_quantity, original_unit_cost_default in items_list:
                item_total = final_quantity * final_unit_cost
                PurchaseOrderItem.objects.create(
                    purchase_order=po,
                    item=req_item.item,
                    quantity_ordered=final_quantity,
                    unit_cost=final_unit_cost,
                    total_cost=item_total
                )
                total_amount += item_total

                # Track edits - IMPROVED VERSION
                original_quantity = req_item.quantity_requested
                
                # Check if this item was in the edited_items_map
                supplier_id = supplier.supplier_id if supplier else 'no_supplier'
                key = f"{req_item.item.item_id}_{supplier_id}_{requisition.requisition_id}"
                
                if key in edited_items_map:
                    # Item was edited by user
                    edited_item_data = edited_items_map[key]
                    
                    # Get the ORIGINAL values from the frontend
                    map_original_quantity = edited_item_data.get('original_quantity')
                    map_original_unit_cost = edited_item_data.get('original_unit_cost')
                    map_edited_quantity = edited_item_data.get('edited_quantity')
                    map_edited_unit_cost = edited_item_data.get('edited_unit_cost')
                    
                    print(f"[DEBUG EDIT LOG - EDITED ITEM] Item: {req_item.item.name}")
                    print(f"  Frontend says: Qty {map_original_quantity}→{map_edited_quantity}, Cost ${map_original_unit_cost}→${map_edited_unit_cost}")
                    print(f"  Backend using: Qty {final_quantity}, Cost ${final_unit_cost}")
                    
                    # Only log if there was an actual change
                    quantity_changed = abs(map_original_quantity - map_edited_quantity) > 0.001
                    cost_changed = abs(map_original_unit_cost - map_edited_unit_cost) > 0.001
                    
                    if quantity_changed or cost_changed:
                        edited_items_count += 1
                        edit_note = f"{req_item.item.name}: Qty {map_original_quantity}→{map_edited_quantity}, Cost ${map_original_unit_cost}→${map_edited_unit_cost}"
                        po_edit_notes.append(edit_note)
                        print(f"  [DEBUG] Item was edited by user: {edit_note}")
                    else:
                        print(f"  [DEBUG] Item in edit map but values are same (no actual change)")
                else:
                    # Item was NOT edited - compare with calculated defaults
                    print(f"[DEBUG EDIT LOG - NON-EDITED ITEM] Item: {req_item.item.name}")
                    print(f"  Original Qty: {original_quantity}, Final Qty: {final_quantity}")
                    print(f"  Original Cost: {original_unit_cost_default}, Final Cost: {final_unit_cost}")
                    
                    quantity_changed = original_quantity != final_quantity
                    cost_changed = abs(original_unit_cost_default - final_unit_cost) > 0.001
                    
                    if quantity_changed or cost_changed:
                        # This shouldn't happen for non-edited items unless there's a bug
                        print(f"  [WARNING] Non-edited item shows changes! This might be a bug.")
                        print(f"  [WARNING] original_unit_cost_default={original_unit_cost_default}, final_unit_cost={final_unit_cost}")
                        
                        # For safety, we might still want to log this
                        edited_items_count += 1
                        edit_note = f"{req_item.item.name}: Qty {original_quantity}→{final_quantity}, Cost ${original_unit_cost_default}→${final_unit_cost}"
                        po_edit_notes.append(edit_note)

            if po_edit_notes:
                po.po_notes = (po.po_notes + "<br>\n\nEdits made:\n- " + "\n- ".join(po_edit_notes)) if po.po_notes else "Edits made:\n- " + "\n- ".join(po_edit_notes)
                po.save()
                edit_notes.extend(po_edit_notes)
                POLog.objects.create(
                    purchase_order=po,
                    action='Edited',
                    action_by=employee,
                    description=f"Edited {edited_items_count} items during creation",
                    changes={'edited_items': edited_items_count, 'notes': po_edit_notes}
                )

            po.total_amount = total_amount
            po.save()
            print(f"[DEBUG] PO-{po.po_id} Total Amount: {po.total_amount:.2f}")
            created_pos.append(f'PO-{po.po_id} ({supplier.name}: ${total_amount:.2f}) from {len(supplier_requisitions)} reqs')

        if not created_pos:
            messages.error(request, 'Failed to create any purchase orders.')
            return redirect('purchase_order_dashboard')

        success_msg = f'Successfully created {len(created_pos)} purchase order(s) from {len(requisitions)} requisition(s): ' + ', '.join(created_pos)
        if edit_notes:
            success_msg += f" with {len(edit_notes)} item adjustment(s)"
        messages.success(request, success_msg)
        print(f"[DEBUG] {success_msg}")

        return redirect('purchase_order_dashboard')

    except Exception as e:
        messages.error(request, f'Error creating purchase orders: {str(e)}')
        print(f"[ERROR] Exception in create_po: {str(e)}")
        import traceback
        print(traceback.format_exc())
        return redirect('purchase_order_dashboard')
    
def update_supplier_response(request, po_id):
    if request.method != 'POST':
        return redirect('purchase_order_dashboard')
    
    employee_id = request.session.get('employee_id')
    if not employee_id:
        return redirect('login')
    
    try:
        employee = Employee.objects.get(employee_id=employee_id)
        po = PurchaseOrder.objects.get(po_id=po_id, branch=employee.branch)
        
        response = request.POST.get('response')
        
        if response in ['accepted', 'rejected']:
            po.supplier_response = response
            po.supplier_response_date = timezone.now()
            
            # UPDATED: Use more descriptive statuses
            if response == 'accepted':
                po.status = 'supplier_confirmed'  # CHANGED FROM 'Ordered'
                # Create log entry
                POLog.objects.create(
                    purchase_order=po,
                    action='Supplier Confirmed',
                    action_by=employee,
                    description=f"Supplier confirmed the purchase order"
                )
                messages.success(request, f'PO #{po.po_id} marked as confirmed by supplier.')
            else:
                po.status = 'supplier_declined'  # NEW STATUS
                # Create log entry for rejection
                POLog.objects.create(
                    purchase_order=po,
                    action='Supplier Declined',
                    action_by=employee,
                    description=f"Supplier declined the purchase order"
                )
                messages.success(request, f'PO #{po.po_id} marked as declined by supplier.')
            
            po.save()
            
        else:
            messages.error(request, 'Invalid response type.')
            
    except PurchaseOrder.DoesNotExist:
        messages.error(request, 'Purchase order not found.')
    except Exception as e:
        messages.error(request, f'Error updating supplier response: {str(e)}')
    
    return redirect('purchase_order_dashboard')