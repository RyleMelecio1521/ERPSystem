from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.utils import timezone
from main.models import Employee, Requisition, RequisitionItem, Item, SupplierItem
import logging

logger = logging.getLogger(__name__)

def create_requisition(request):
    if request.method == 'POST':
        try:
            # Get employee from session
            employee_id = request.session.get('employee_id')
            if not employee_id:
                messages.error(request, 'Please log in to create a requisition.')
                print("No employee ID in session. Redirecting to login.")
                return redirect('login')
                
            employee = Employee.objects.get(employee_id=employee_id)
            print(f"Employee: {employee.first_name} {employee.last_name} (ID: {employee_id})")

            # Extract form data
            title = request.POST.get('title', '').strip()
            description = request.POST.get('description', '').strip()
            priority_level = request.POST.get('priority_level', '').strip()
            needed_by = request.POST.get('needed_by')
            requisition_type = request.POST.get('type', 'IN')

            print(f"Form Data - Title: {title}, Description: {description}, Priority: {priority_level}, Needed by: {needed_by}, Type: {requisition_type}")

            # Validate required fields
            if not title or not description or not needed_by or not priority_level:
                messages.error(request, 'All required fields must be filled.')
                print("Validation failed. Missing required fields.")
                return redirect('staff_dashboard')
            
            # Create Requisition record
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
                total_cost=0.00
            )
            print(f"Requisition created with ID: {requisition.requisition_id}")

            # Extract item details
            item_ids = request.POST.getlist('item_id[]')
            quantities = request.POST.getlist('quantity[]')
            specifications = request.POST.getlist('specifications[]')
            unit_costs = request.POST.getlist('unit_cost[]')
            supplier_ids = request.POST.getlist('supplier_id[]')

            print(f"Items received: {item_ids}")
            items_created = 0
            total_cost = 0.0
            
            for i in range(len(item_ids)):
                item_id = item_ids[i]
                quantity = quantities[i] if i < len(quantities) else '0'
                supplier_id = supplier_ids[i] if i < len(supplier_ids) else None

                if not item_id or not quantity or int(quantity) <= 0:
                    print(f"Skipping invalid item at index {i}: item_id={item_id}, quantity={quantity}")
                    continue  # Skip invalid items

                try:
                    item = Item.objects.get(item_id=item_id)
                    supplier = None
                    unit_cost = float(item.unit_cost or 0)

                    if supplier_id:
                        try:
                            supplier_item = SupplierItem.objects.get(
                                supplier_id=supplier_id,
                                item=item,
                                is_active=True
                            )
                            supplier = supplier_item.supplier
                            unit_cost = float(supplier_item.unit_cost)
                        except SupplierItem.DoesNotExist:
                            messages.warning(
                                request,
                                f"Supplier with ID {supplier_id} does not supply item '{item.name}'. Skipping supplier."
                            )
                            print(f"Supplier with ID {supplier_id} does not supply item '{item.name}'")
                            supplier = None
                    else:
                        supplier_item = SupplierItem.objects.filter(item=item, is_active=True).first()
                        if supplier_item:
                            supplier = supplier_item.supplier
                            unit_cost = float(supplier_item.unit_cost)

                    # Override unit cost if provided in form
                    if i < len(unit_costs) and unit_costs[i]:
                        try:
                            unit_cost = float(unit_costs[i])
                        except ValueError:
                            pass

                    item_total_cost = unit_cost * int(quantity)
                    total_cost += item_total_cost

                    # Create RequisitionItem
                    RequisitionItem.objects.create(
                        requisition=requisition,
                        item=item,
                        supplier=supplier,
                        quantity_requested=int(quantity),
                        remarks=specifications[i] if i < len(specifications) else ''
                    )

                    print(f"Added Item - ID: {item.item_id}, Name: {item.name}, Quantity: {quantity}, Supplier: {supplier}, Unit cost: {unit_cost}, Total cost: {item_total_cost}")
                    items_created += 1

                except Item.DoesNotExist:
                    messages.warning(request, f'Item with ID {item_id} not found.')
                    print(f"Item with ID {item_id} not found. Skipping.")
                    continue
                except ValueError as e:
                    messages.warning(request, f'Invalid quantity for item: {e}')
                    print(f"Invalid quantity for item at index {i}: {e}")
                    continue
            
            if items_created == 0:
                requisition.delete()
                messages.error(request, 'No valid items were added to the requisition.')
                print("No valid items were added. Requisition deleted.")
                return redirect('staff_dashboard')
            
            # Update total cost
            requisition.total_cost = total_cost
            requisition.save()
            print(f"Requisition total cost updated: {total_cost}")

            messages.success(
                request,
                f'Requisition #{requisition.requisition_id} submitted successfully with {items_created} items! Total cost: ${total_cost:.2f}'
            )
            print(f"Requisition #{requisition.requisition_id} successfully submitted with {items_created} items.")
            return redirect('staff_dashboard')
        
        except Employee.DoesNotExist:
            messages.error(request, 'Employee profile not found.')
            print("Employee profile not found. Redirecting to login.")
            return redirect('login')
        except Exception as e:
            logger.error(f"Error creating requisition: {str(e)}", exc_info=True)
            messages.error(request, f'Error creating requisition: {str(e)}')
            print(f"Error creating requisition: {str(e)}")
            return redirect('staff_dashboard')
    
    return redirect('staff_dashboard')
