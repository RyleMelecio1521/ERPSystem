from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.utils import timezone
from ..models import PurchaseOrder, DeliveryReceipt, Employee, POLog, ReceivingInspection, ReceivingInspectionItem, ReturnSlip, ReturnSlipItem, PurchaseOrderItem
import json
import logging

logger = logging.getLogger(__name__)

def incoming_deliveries(request):
    employee_id = request.session.get("employee_id")
    if not employee_id:
        return redirect('login')
    
    try:
        employee = Employee.objects.get(employee_id=employee_id)
        branch = employee.branch
        
        # Get all POs with status 'supplier_confirmed' (waiting for delivery)
        incoming_pos = PurchaseOrder.objects.filter(
            branch=branch,
            status='supplier_confirmed'
        ).select_related('supplier', 'created_by').order_by('-approved_at')
        
        # Get recently delivered POs for history
        delivered_pos = PurchaseOrder.objects.filter(
            branch=branch,
            status='delivered_for_inspection'
        ).select_related('supplier').order_by('-delivery_receipts__delivery_date')[:10]
        
        context = {
            'employee': employee,
            'branch_name': branch.name,
            'incoming_pos': incoming_pos,
            'delivered_pos': delivered_pos,
            'today': timezone.now(),
        }
        
        return render(request, 'main/inventory.html', context)
        
    except Employee.DoesNotExist:
        messages.error(request, 'Employee not found.')
        return redirect('login')

def mark_as_delivered(request, po_id):
    if request.method != 'POST':
        return redirect('incoming_deliveries')
    
    employee_id = request.session.get("employee_id")
    if not employee_id:
        return redirect('login')
    
    try:
        employee = Employee.objects.get(employee_id=employee_id)
        po = get_object_or_404(PurchaseOrder, po_id=po_id, branch=employee.branch)
        
        # Get form data
        dr_number = request.POST.get('dr_number')
        delivery_date = request.POST.get('delivery_date')
        shipping_cost = request.POST.get('shipping_cost')
        reference_number = request.POST.get('reference_number')
        
        # Validate required fields
        if not dr_number or not delivery_date:
            messages.error(request, 'Delivery Receipt Number and Delivery Date are required.')
            return redirect('incoming_deliveries')
        
        # Check if DR number already exists
        if DeliveryReceipt.objects.filter(dr_number=dr_number).exists():
            messages.error(request, f'Delivery Receipt #{dr_number} already exists.')
            return redirect('incoming_deliveries')
        
        # Create delivery receipt
        delivery_receipt = DeliveryReceipt.objects.create(
            purchase_order=po,
            dr_number=dr_number,
            delivery_date=delivery_date,
            shipping_cost=shipping_cost if shipping_cost else None,
            reference_number=reference_number if reference_number else None,
            received_by=employee
        )
        
        # Handle file upload if provided
        if 'attached_file' in request.FILES:
            delivery_receipt.attached_file = request.FILES['attached_file']
            delivery_receipt.save()
        
        # Update PO status
        po.status = 'delivered_for_inspection'
        po.save()
        
        # Create log entry
        POLog.objects.create(
            purchase_order=po,
            action='Delivered',
            action_by=employee,
            description=f"Marked as delivered with DR#{dr_number}",
            changes={
                'dr_number': dr_number,
                'delivery_date': delivery_date,
                'shipping_cost': shipping_cost
            }
        )
        
        messages.success(request, f'PO #{po.po_id} marked as delivered successfully!')
        
    except PurchaseOrder.DoesNotExist:
        messages.error(request, 'Purchase order not found.')
    except Exception as e:
        logger.error(f"Error marking PO as delivered: {str(e)}")
        messages.error(request, f'Error marking as delivered: {str(e)}')
    
    return redirect('incoming_deliveries')

def submit_receiving_report(request, po_id):
    if request.method != 'POST':
        return redirect('inventory_dashboard')
    
    employee_id = request.session.get("employee_id")
    if not employee_id:
        return redirect('login')
    
    try:
        employee = Employee.objects.get(employee_id=employee_id)
        po = get_object_or_404(PurchaseOrder, po_id=po_id, branch=employee.branch)
        
        # Check if inspection already exists for this PO
        existing_inspection = ReceivingInspection.objects.filter(purchase_order=po).first()
        if existing_inspection:
            return JsonResponse({
                'success': False, 
                'error': 'A receiving inspection already exists for this purchase order.'
            })
        
        # Create receiving inspection record
        inspection = ReceivingInspection.objects.create(
            purchase_order=po,
            inspected_by=employee,
            status='submitted',
            notes=request.POST.get('inspection_notes', '')
        )
        
        # Process each item from the form
        items_data = json.loads(request.POST.get('items_data', '[]'))
        return_items = []
        total_accepted = 0
        total_returned = 0
        
        for item_data in items_data:
            po_item = PurchaseOrderItem.objects.get(
                po_item_id=item_data['po_item_id'],
                purchase_order=po
            )
            
            # Get quantities from form data
            delivered_qty = item_data.get('delivered_quantity', 0)
            return_qty = item_data.get('return_quantity', 0)
            accepted_qty = item_data.get('accepted_quantity', 0)
            status = item_data.get('status', 'good')
            
            # Ensure status is not too long for database
            if len(status) > 20:
                status = status[:20]
            
            # Validate quantities
            if delivered_qty < return_qty:
                return JsonResponse({
                    'success': False, 
                    'error': f'Return quantity cannot exceed delivered quantity for {po_item.item.name}'
                })
            
            # Track totals
            total_accepted += accepted_qty
            total_returned += return_qty
            
            # Create inspection item
            inspection_item = ReceivingInspectionItem.objects.create(
                inspection=inspection,
                po_item=po_item,
                ordered_quantity=item_data['ordered_quantity'],
                delivered_quantity=delivered_qty,
                accepted_quantity=accepted_qty,
                returned_quantity=return_qty,
                status=status,
                return_reason=item_data.get('return_reason', ''),
                notes=item_data.get('notes', '')
            )
            
            # Track items for return slip (any item with returns)
            if return_qty > 0:
                return_items.append({
                    'po_item': po_item,
                    'inspection_item': inspection_item,
                    'quantity': return_qty,
                    'reason': item_data.get('return_reason', '')
                })
        
        # Handle return slip generation if there are return items
        return_slip_generated = False
        return_slip_number = None
        
        if return_items and request.POST.get('generate_return_slip') == 'true':
            # Let the model handle unique return slip number generation
            return_slip = ReturnSlip.objects.create(
                purchase_order=po,
                inspection=inspection,
                created_by=employee,
                reason=request.POST.get('return_slip_reason', 'Items marked for return during receiving inspection'),
                status='pending'
            )
            
            # Get the generated return slip number
            return_slip_number = return_slip.return_slip_number
            
            # Create return slip items
            for return_item_data in return_items:
                ReturnSlipItem.objects.create(
                    return_slip=return_slip,
                    inspection_item=return_item_data['inspection_item'],
                    quantity=return_item_data['quantity'],
                    reason=return_item_data['reason']
                )
            
            inspection.return_slip_generated = True
            inspection.return_slip_number = return_slip_number
            inspection.save()
            return_slip_generated = True
            
            # Log return slip creation
            POLog.objects.create(
                purchase_order=po,
                action='Return Slip Created',
                action_by=employee,
                description=f"Return slip {return_slip_number} created with {len(return_items)} items",
                changes={
                    'return_slip_number': return_slip_number,
                    'return_items_count': len(return_items),
                    'total_returned_quantity': total_returned
                }
            )
        
        # Update PO status
        po.status = 'awaiting_receiving_approval'
        po.save()
        
        # Create log entry
        POLog.objects.create(
            purchase_order=po,
            action='Receiving Inspection Completed',
            action_by=employee,
            description=f"Receiving inspection completed - Accepted: {total_accepted}, Returned: {total_returned}",
            changes={
                'status': 'awaiting_receiving_approval',
                'inspection_id': inspection.inspection_id,
                'total_accepted': total_accepted,
                'total_returned': total_returned,
                'return_slip_generated': return_slip_generated
            }
        )
        
        # Return JSON response with detailed information
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': True,
                'return_slip_generated': return_slip_generated,
                'return_slip_number': return_slip_number,
                'total_accepted': total_accepted,
                'total_returned': total_returned,
                'message': f'Receiving report for PO #{po.po_id} submitted successfully!'
            })
        else:
            if return_slip_generated:
                messages.success(request, f'Receiving report submitted! Return slip {return_slip_number} generated. Accepted: {total_accepted} items, Returned: {total_returned} items.')
            else:
                messages.success(request, f'Receiving report for PO #{po.po_id} submitted successfully! Accepted: {total_accepted} items.')
        
    except PurchaseOrder.DoesNotExist:
        error_msg = 'Purchase order not found.'
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'error': error_msg})
        else:
            messages.error(request, error_msg)
    except Exception as e:
        logger.error(f"Error submitting receiving report: {str(e)}")
        error_msg = f'Error submitting receiving report: {str(e)}'
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'error': error_msg})
        else:
            messages.error(request, error_msg)
    
    return redirect('inventory_dashboard')