from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.utils import timezone
from main.models import Employee, Requisition, RequisitionItem, Item
import logging

logger = logging.getLogger(__name__)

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
            title = request.POST.get('title', '')
            description = request.POST.get('description', '')
            priority_level = request.POST.get('priority_level', '')
            needed_by = request.POST.get('needed_by')
            requisition_type = request.POST.get('type', 'IN')
            
            # Validate required fields
            if not title:
                messages.error(request, 'Requisition title is required.')
                return redirect('staff_dashboard')
            
            if not description:
                messages.error(request, 'Requisition description is required.')
                return redirect('staff_dashboard')
            
            if not needed_by:
                messages.error(request, 'Date needed is required.')
                return redirect('staff_dashboard')
            
            if not priority_level:
                messages.error(request, 'Please select a priority level.')
                return redirect('staff_dashboard')
            
            # Create Requisition record WITHOUT total_cost calculation
            requisition = Requisition.objects.create(
                branch=employee.branch,
                requested_by=employee,
                title=title,
                remarks=description,
                priority_level=priority_level,
                needed_by=needed_by,
                requisition_type=requisition_type,
                status='Pending',
                created_at=timezone.now(),
                total_cost=0.00  # Set initial value to avoid null
            )
            
            # Create Requisition Items and calculate total cost
            item_ids = request.POST.getlist('item_id[]')
            quantities = request.POST.getlist('quantity[]')
            specifications = request.POST.getlist('specifications[]')
            unit_costs = request.POST.getlist('unit_cost[]')
            
            items_created = 0
            total_cost = 0.00
            
            for i in range(len(item_ids)):
                item_id = item_ids[i]
                quantity = quantities[i] if i < len(quantities) else '0'
                
                # Validate item selection and quantity
                if item_id and quantity and int(quantity) > 0:
                    try:
                        item = Item.objects.get(item_id=item_id)
                        
                        # Calculate item cost
                        unit_cost = float(unit_costs[i]) if i < len(unit_costs) and unit_costs[i] else float(item.unit_cost or 0)
                        item_total_cost = unit_cost * int(quantity)
                        total_cost += item_total_cost
                        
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
                requisition.delete()
                messages.error(request, 'No valid items were added to the requisition.')
                return redirect('staff_dashboard')
            
            # Update requisition with calculated total cost
            requisition.total_cost = total_cost
            requisition.save()
            
            messages.success(request, f'Requisition #{requisition.requisition_id} submitted successfully with {items_created} items! Total cost: ${total_cost:.2f}')
            return redirect('staff_dashboard')
            
        except Employee.DoesNotExist:
            messages.error(request, 'Employee profile not found.')
            return redirect('login')
        except Exception as e:
            logger.error(f"Error creating requisition: {str(e)}", exc_info=True)
            messages.error(request, f'Error creating requisition: {str(e)}')
            return redirect('staff_dashboard')
    
    return redirect('staff_dashboard')