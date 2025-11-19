from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.utils import timezone
from main.models import Employee, Requisition, RequisitionItem, Item

def create_requisition(request):
    if request.method == 'POST':
        try:
            # FIX: Get employee from session instead of request.user
            employee_id = request.session.get('employee_id')
            if not employee_id:
                messages.error(request, 'Please log in to create a requisition.')
                return redirect('login')
                
            employee = Employee.objects.get(employee_id=employee_id)
            
            # Extract form data
            remarks = request.POST.get('remarks', '')
            description = request.POST.get('description', '')
            priority_level = request.POST.get('priority_level', 'medium')
            needed_by = request.POST.get('needed_by')
            justification = request.POST.get('justification', '')
            notes = request.POST.get('notes', '')
            
            # Validate required fields
            if not remarks:
                messages.error(request, 'Requisition title is required.')
                return redirect('staff_dashboard')
            
            # Create Requisition record
            requisition = Requisition.objects.create(
                branch=employee.branch,
                requested_by=employee,
                remarks=remarks,
                status='Pending',
                created_at=timezone.now(),
            )
            
            # Create Requisition Items
            item_ids = request.POST.getlist('item_id[]')
            quantities = request.POST.getlist('quantity[]')
            units = request.POST.getlist('unit[]')
            categories = request.POST.getlist('category[]')
            unit_costs = request.POST.getlist('unit_cost[]')
            specifications = request.POST.getlist('specifications[]')
            
            for i in range(len(item_ids)):
                if item_ids[i] and quantities[i]:
                    try:
                        item = Item.objects.get(item_id=item_ids[i])
                        
                        RequisitionItem.objects.create(
                            requisition=requisition,
                            item=item,
                            quantity_requested=quantities[i],
                            remarks=specifications[i] if i < len(specifications) else ''
                        )
                        
                    except Item.DoesNotExist:
                        messages.warning(request, f'Item with ID {item_ids[i]} not found.')
                        continue
            
            messages.success(request, f'Requisition #{requisition.requisition_id} submitted successfully!')
            return redirect('staff_dashboard')
            
        except Employee.DoesNotExist:
            messages.error(request, 'Employee profile not found.')
            return redirect('login')
        except Exception as e:
            messages.error(request, f'Error creating requisition: {str(e)}')
            return redirect('staff_dashboard')
    
    # If GET request, redirect to dashboard
    return redirect('staff_dashboard')