from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.utils import timezone
from django.http import JsonResponse
from main.models import Employee, Requisition, RequisitionItem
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

def get_requisition_details(request, requisition_id):
    """Return requisition details as JSON for the view modal."""
    try:
        employee_id = request.session.get('employee_id')
        manager = Employee.objects.get(employee_id=employee_id)
        
        requisition = get_object_or_404(Requisition, requisition_id=requisition_id, is_deleted=False)
        
        # Check permission
        if requisition.branch != manager.branch:
            return JsonResponse({'success': False, 'message': 'Permission denied'}, status=403)
        
        # Serialize items
        items_data = []
        for req_item in requisition.items.all():
            items_data.append({
                'item_name': req_item.item.name,
                'quantity': req_item.quantity,
                'unit_cost': float(req_item.unit_cost or 0),
            })
        
        # Serialize requisition
        req_data = {
            'requisition_id': requisition.requisition_id,
            'remarks': requisition.remarks,
            'created_at': requisition.created_at.strftime('%Y-%m-%d %H:%M'),
            'needed_by': requisition.needed_by.strftime('%Y-%m-%d') if requisition.needed_by else 'N/A',
            'priority_level': getattr(requisition, 'priority_level', 'N/A'),
            'status': requisition.status,
            'requested_by': {
                'first_name': requisition.requested_by.first_name,
                'last_name': requisition.requested_by.last_name,
            },
            'items': items_data,
        }
        
        return JsonResponse({'success': True, 'requisition': req_data})
    
    except Employee.DoesNotExist:
        return JsonResponse({'success': False, 'message': 'Employee not found'}, status=403)
    except Exception as e:
        logger.exception("Error getting requisition details")
        return JsonResponse({'success': False, 'message': str(e)}, status=500)