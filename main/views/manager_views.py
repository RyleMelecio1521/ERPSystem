from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.utils import timezone
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
import json
from main.models import Employee, Requisition, RequisitionItem, SupplierItem, Inventory, PurchaseOrder
import logging

logger = logging.getLogger(__name__)

def approve_requisition(request, requisition_id):
    if request.method == 'POST':
        try:
            employee_id = request.session.get('employee_id')
            manager = Employee.objects.get(employee_id=employee_id)
            
            requisition = get_object_or_404(Requisition, requisition_id=requisition_id, is_deleted=False)
            
            # Check if manager has permission to approve this requisition (same branch)
            if requisition.branch != manager.branch:
                messages.error(request, 'You do not have permission to approve this requisition.')
                return redirect('manager_dashboard')

            if requisition.requisition_type == 'IN':
                # Stock In: approve directly and create PO
                requisition.status = 'Approved'
                requisition.approved_by = manager
                requisition.approved_at = timezone.now()
                requisition.save()

                # Create Purchase Order
                for req_item in requisition.items.all():
                    supplier_item = SupplierItem.objects.filter(
                        item=req_item.item, 
                        is_active=True
                    ).first()
                    
                    if supplier_item:
                        po = PurchaseOrder.objects.create(
                            requisition=requisition,
                            branch=requisition.branch,
                            supplier=supplier_item.supplier,
                            total_amount=requisition.total_cost,
                            created_by=manager
                        )
                        # Optional: send email, generate PDF, etc.
                
                messages.success(request, f'Requisition #{requisition_id} approved and PO created!')

            elif requisition.requisition_type == 'OUT':
                # Stock Out: mark as pending superadmin approval
                requisition.status = 'Pending'
                requisition.approved_by = manager
                requisition.approved_at = timezone.now()
                requisition.save()
                messages.success(request, f'Requisition #{requisition_id} sent to SuperAdmin for approval!')
            else:
                # Default behavior for other types
                requisition.status = 'Approved'
                requisition.approved_by = manager
                requisition.approved_at = timezone.now()
                requisition.save()
                messages.success(request, f'Requisition #{requisition_id} has been approved successfully!')

        except Employee.DoesNotExist:
            messages.error(request, 'Manager profile not found.')
        except Exception as e:
            messages.error(request, f'Error approving requisition: {str(e)}')
    
    return redirect('manager_dashboard')

def reject_requisition(request, requisition_id):
    if request.method == 'POST':
        try:
            employee_id = request.session.get('employee_id')
            manager = Employee.objects.get(employee_id=employee_id)
            
            requisition = get_object_or_404(Requisition, requisition_id=requisition_id, is_deleted=False)
            
            # Check if manager has permission to reject this requisition (same branch)
            if requisition.branch != manager.branch:
                messages.error(request, 'You do not have permission to reject this requisition.')
                return redirect('manager_dashboard')
            
            requisition.status = 'Rejected'
            requisition.approved_by = manager
            requisition.approved_at = timezone.now()
            requisition.save()
            
            messages.success(request, f'Requisition #{requisition_id} has been rejected.')
            
        except Employee.DoesNotExist:
            messages.error(request, 'Manager profile not found.')
        except Exception as e:
            messages.error(request, f'Error rejecting requisition: {str(e)}')
    
    return redirect('manager_dashboard')

def delete_requisition(request, requisition_id):
    if request.method == 'POST':
        try:
            employee_id = request.session.get('employee_id')
            manager = Employee.objects.get(employee_id=employee_id)
            
            requisition = get_object_or_404(Requisition, requisition_id=requisition_id, is_deleted=False)
            
            # Check if manager has permission to delete this requisition (same branch)
            if requisition.branch != manager.branch:
                messages.error(request, 'You do not have permission to delete this requisition.')
                return redirect('manager_dashboard')
            
            deletion_reason = request.POST.get('deletion_reason', '').strip()
            if not deletion_reason:
                messages.error(request, 'Please provide a reason for deletion.')
                return redirect('manager_dashboard')
            
            # Soft delete the requisition
            requisition.is_deleted = True
            requisition.deleted_by = manager
            requisition.deleted_at = timezone.now()
            requisition.deletion_reason = deletion_reason
            requisition.save()
            
            messages.success(request, f'Requisition #{requisition_id} has been deleted successfully!')
            
        except Employee.DoesNotExist:
            messages.error(request, 'Manager profile not found.')
        except Exception as e:
            messages.error(request, f'Error deleting requisition: {str(e)}')
    
    return redirect('manager_dashboard')

@csrf_exempt
@require_http_methods(["POST"])
def update_requisition_items(request, requisition_id):
    """Update requisition items with comprehensive edit history tracking"""
    try:
        employee_id = request.session.get('employee_id')
        manager = Employee.objects.get(employee_id=employee_id)
        
        requisition = get_object_or_404(Requisition, requisition_id=requisition_id, is_deleted=False)
        
        # Check permission
        if requisition.branch != manager.branch:
            return JsonResponse({'success': False, 'message': 'Permission denied'}, status=403)
        
        # Allow updates for pending AND edited requisitions
        if requisition.status not in ['Pending', 'Edited']:
            return JsonResponse({'success': False, 'message': 'Can only update pending or previously edited requisitions'}, status=400)
        
        data = json.loads(request.body)
        suppliers_data = data.get('suppliers', [])
        manager_notes = data.get('manager_notes', '').strip()
        
        if not manager_notes:
            return JsonResponse({'success': False, 'message': 'Manager notes are required for editing'}, status=400)
        
        total_cost = 0
        updated_items = []
        edit_changes = []
        
        # Store old values before updating for history
        old_items_data = []
        old_total_cost = float(requisition.total_cost)
        
        for req_item in requisition.items.all().select_related('item'):
            old_items_data.append({
                'item_name': req_item.item.name,
                'old_quantity': req_item.quantity_requested,
                'old_unit_cost': float(req_item.item.unit_cost or 0),
                'old_total': req_item.quantity_requested * (req_item.item.unit_cost or 0)
            })
        
        # Update requisition items
        for supplier_data in suppliers_data:
            for item_data in supplier_data['items']:
                # Find the requisition item to update
                requisition_item = RequisitionItem.objects.filter(
                    requisition=requisition,
                    item__name=item_data['item_name']
                ).select_related('item').first()
                
                if requisition_item:
                    # Store old values for history
                    old_quantity = requisition_item.quantity_requested
                    old_unit_cost = float(requisition_item.item.unit_cost or 0)
                    old_total = old_quantity * old_unit_cost
                    
                    # Update quantity in requisition item
                    requisition_item.quantity_requested = item_data['quantity']
                    requisition_item.save()
                    
                    # Update unit cost in the Item model
                    requisition_item.item.unit_cost = item_data['unit_cost']
                    requisition_item.item.save()
                    
                    # Calculate new item total
                    item_total = item_data['quantity'] * item_data['unit_cost']
                    total_cost += item_total
                    
                    # Track changes for history
                    if old_quantity != item_data['quantity'] or old_unit_cost != item_data['unit_cost']:
                        edit_changes.append({
                            'item_name': item_data['item_name'],
                            'old_quantity': old_quantity,
                            'new_quantity': item_data['quantity'],
                            'old_unit_cost': old_unit_cost,
                            'new_unit_cost': item_data['unit_cost'],
                            'old_total': old_total,
                            'new_total': item_total
                        })
                    
                    updated_items.append({
                        'item_name': item_data['item_name'],
                        'old_quantity': old_quantity,
                        'new_quantity': item_data['quantity'],
                        'old_unit_cost': old_unit_cost,
                        'new_unit_cost': item_data['unit_cost'],
                        'item_total': item_total
                    })
        
        # Create edit history entry
        edit_history_entry = {
            'edit_id': f'edit_{timezone.now().strftime("%Y%m%d_%H%M%S")}',
            'edited_by': {
                'id': manager.employee_id,
                'name': f"{manager.first_name} {manager.last_name}"
            },
            'edited_at': timezone.now().isoformat(),
            'manager_notes': manager_notes,
            'changes': edit_changes,
            'old_total': old_total_cost,
            'new_total': total_cost
        }
        
        # Initialize or update edit history array
        if not requisition.edit_history:
            requisition.edit_history = []
        
        # Add new edit entry to history
        requisition.edit_history.append(edit_history_entry)
        
        # Keep only last 20 edit entries to prevent infinite growth
        if len(requisition.edit_history) > 20:
            requisition.edit_history = requisition.edit_history[-20:]
        
        # Update the requisition with new fields
        requisition.total_cost = total_cost
        requisition.manager_notes = manager_notes  # Store latest notes
        requisition.edited_by_manager = manager
        requisition.edited_at = timezone.now()
        requisition.status = 'Edited'
        requisition.save()
        
        # Log the activity with detailed information
        try:
            from ..models import Activity
            change_summary = ", ".join([
                f"{change['item_name']}: {change['old_quantity']}→{change['new_quantity']} units, ${change['old_unit_cost']}→${change['new_unit_cost']}/unit"
                for change in edit_changes
            ]) if edit_changes else "No quantity/cost changes"
            
            Activity.objects.create(
                actor_employee=manager,
                verb="Edited",
                description=f"Manager {manager.first_name} {manager.last_name} edited requisition #{requisition_id} (Edit #{len(requisition.edit_history)}). Changes: {change_summary}. Notes: {manager_notes}"
            )
        except Exception as e:
            logger.error(f"Failed to log activity for requisition edit: {e}")
        
        logger.info(f"Updated requisition #{requisition_id}: Edit #{len(requisition.edit_history)}, {len(updated_items)} items modified, total: ${total_cost:.2f}")
        
        return JsonResponse({
            'success': True, 
            'message': 'Requisition updated successfully',
            'updated_items': updated_items,
            'calculated_total': total_cost,
            'edit_history_count': len(requisition.edit_history),
            'edit_number': len(requisition.edit_history)
        })
    
    except Employee.DoesNotExist:
        return JsonResponse({'success': False, 'message': 'Employee not found'}, status=403)
    except Exception as e:
        logger.exception("Error updating requisition items")
        return JsonResponse({'success': False, 'message': str(e)}, status=500)

def get_requisition_details(request, requisition_id):
    """Return requisition details as JSON for the view modal."""
    try:
        employee_id = request.session.get('employee_id')
        manager = Employee.objects.get(employee_id=employee_id)
        
        requisition = get_object_or_404(Requisition, requisition_id=requisition_id, is_deleted=False)
        
        # Check permission
        if requisition.branch != manager.branch:
            return JsonResponse({'success': False, 'message': 'Permission denied'}, status=403)
        
        # Get all items with their suppliers and stock information
        suppliers_data = {}  # Group by supplier
        
        for req_item in requisition.items.all().select_related('item', 'item__category'):
            # Get supplier for this item
            supplier_item = SupplierItem.objects.filter(
                item=req_item.item, 
                is_active=True
            ).select_related('supplier').first()
            
            supplier_name = "No Supplier"
            supplier_id = None
            
            if supplier_item:
                supplier_name = supplier_item.supplier.name
                supplier_id = supplier_item.supplier.supplier_id
            
            # Get stock on hand for this item in the current branch
            inventory = Inventory.objects.filter(
                item=req_item.item,
                branch=requisition.branch
            ).first()
            
            stock_on_hand = inventory.stock_on_hand if inventory else 0
            
            # Create supplier group if it doesn't exist
            if supplier_id not in suppliers_data:
                suppliers_data[supplier_id] = {
                    'supplier_name': supplier_name,
                    'supplier_id': supplier_id,
                    'items': [],
                    'subtotal': 0
                }
            
            # Calculate item total
            item_total = req_item.quantity_requested * (req_item.item.unit_cost or 0)
            
            # Add item to supplier group
            item_data = {
                'item_name': req_item.item.name,
                'quantity': req_item.quantity_requested,
                'unit_cost': float(req_item.item.unit_cost or 0),
                'item_total': float(item_total),
                'remarks': req_item.remarks or '',
                'category': req_item.item.category.name if req_item.item.category else 'N/A',
                'unit': req_item.item.unit or 'N/A',
                'stock_on_hand': stock_on_hand
            }
            
            suppliers_data[supplier_id]['items'].append(item_data)
            suppliers_data[supplier_id]['subtotal'] += item_total
        
        # Convert suppliers dict to list
        suppliers_list = list(suppliers_data.values())
        
        req_data = {
            'requisition_id': requisition.requisition_id,
            'title': requisition.title,
            'type': requisition.get_requisition_type_display(),  # This should work now
            'remarks': requisition.remarks,
            'created_at': requisition.created_at.strftime('%Y-%m-%d %H:%M'),
            'needed_by': requisition.needed_by.strftime('%Y-%m-%d') if requisition.needed_by else 'N/A',
            'priority_level': getattr(requisition, 'priority_level', 'N/A'),
            'status': requisition.status,
            'requested_by': {
                'first_name': requisition.requested_by.first_name,
                'last_name': requisition.requested_by.last_name,
            },
            'suppliers': suppliers_list,
            'total_cost': float(requisition.total_cost),
            # Include edit history information
            'manager_notes': requisition.manager_notes,
            'edited_by_manager': {
                'first_name': requisition.edited_by_manager.first_name,
                'last_name': requisition.edited_by_manager.last_name,
            } if requisition.edited_by_manager else None,
            'edited_at': requisition.edited_at.strftime('%Y-%m-%d %H:%M') if requisition.edited_at else None,
            'edit_history': requisition.edit_history or [],  # Include full edit history
        }
        
        return JsonResponse({'success': True, 'requisition': req_data})
    
    except Employee.DoesNotExist:
        return JsonResponse({'success': False, 'message': 'Employee not found'}, status=403)
    except Exception as e:
        logger.exception("Error getting requisition details")
        return JsonResponse({'success': False, 'message': str(e)}, status=500)