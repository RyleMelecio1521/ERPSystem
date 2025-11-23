from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.utils import timezone
from main.models import Employee, Requisition, RequisitionItem, Item
import logging

logger = logging.getLogger(__name__)

def create_requisition(request):
    if request.method == 'POST':
        try:
            # Get employee from session
            employee_id = request.session.get('employee_id')
            if not employee_id:
                messages.error(request, 'Please log in to create a requisition.')
                return redirect('login')
                
            employee = Employee.objects.get(employee_id=employee_id)
            
            # Extract form data
            remarks = request.POST.get('remarks', '')
            description = request.POST.get('description', '')
            priority_level = request.POST.get('priority_level', '')
            needed_by = request.POST.get('needed_by')  # Get this field
            
            # Validate required fields
            if not remarks:
                messages.error(request, 'Requisition title is required.')
                return redirect('staff_dashboard')
            
            if not needed_by:  # Validate needed_by
                messages.error(request, 'Date needed is required.')
                return redirect('staff_dashboard')
            
            # Validate priority_level
            if not priority_level:
                messages.error(request, 'Please select a priority level.')
                return redirect('staff_dashboard')
            
            # Combine title and description into remarks
            full_remarks = f"{remarks}"
            if description:
                full_remarks += f"\n\nPurpose: {description}"
            
            # Create Requisition record - INCLUDE needed_by
            requisition = Requisition.objects.create(
                branch=employee.branch,
                requested_by=employee,
                remarks=full_remarks,
                priority_level=priority_level,
                needed_by=needed_by,  # SAVE THIS FIELD
                status='Pending',
                created_at=timezone.now(),
            )
            
            # Create Requisition Items
            item_ids = request.POST.getlist('item_id[]')
            quantities = request.POST.getlist('quantity[]')
            specifications = request.POST.getlist('specifications[]')
            
            items_created = 0
            for i in range(len(item_ids)):
                item_id = item_ids[i]
                quantity = quantities[i] if i < len(quantities) else None
                
                if item_id and quantity and int(quantity) > 0:
                    try:
                        item = Item.objects.get(item_id=item_id)
                        
                        RequisitionItem.objects.create(
                            requisition=requisition,
                            item=item,
                            quantity_requested=int(quantity),
                            remarks=specifications[i] if i < len(specifications) else ''
                        )
                        items_created += 1
                        
                    except Item.DoesNotExist:
                        messages.warning(request, f'Item with ID {item_id} not found.')
                        continue
                    except ValueError as e:
                        messages.warning(request, f'Invalid quantity for item: {e}')
                        continue
            
            if items_created == 0:
                # Delete the requisition if no items were created
                requisition.delete()
                messages.error(request, 'No valid items were added to the requisition.')
                return redirect('staff_dashboard')
            
            messages.success(request, f'Requisition #{requisition.requisition_id} submitted successfully with {items_created} items!')
            return redirect('staff_dashboard')
            
        except Employee.DoesNotExist:
            messages.error(request, 'Employee profile not found.')
            return redirect('login')
        except Exception as e:
            logger.error(f"Error creating requisition: {str(e)}")
            messages.error(request, f'Error creating requisition: {str(e)}')
            return redirect('staff_dashboard')
    
    # If GET request, redirect to dashboard
    return redirect('staff_dashboard')