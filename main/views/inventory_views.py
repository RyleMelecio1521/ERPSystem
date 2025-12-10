from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.utils import timezone
from ..models import PurchaseOrder, DeliveryReceipt, Employee, POLog, ReceivingInspection, ReceivingInspectionItem, ReturnSlip, ReturnSlipItem, PurchaseOrderItem, Requisition, Item, SupplierItem, RequisitionItem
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
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'error': 'Not authenticated'}, status=401)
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
            error_msg = 'Delivery Receipt Number and Delivery Date are required.'
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'error': error_msg}, status=400)
            messages.error(request, error_msg)
            return redirect('inventory_dashboard')
        
        # Check if DR number already exists
        if DeliveryReceipt.objects.filter(dr_number=dr_number).exists():
            error_msg = f'Delivery Receipt #{dr_number} already exists.'
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'error': error_msg}, status=400)
            messages.error(request, error_msg)
            return redirect('inventory_dashboard')
        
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
        
        success_msg = f'PO #{po.po_id} marked as delivered successfully!'
        
        # For AJAX requests, return JSON response
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': True,
                'message': success_msg,
                'redirect_url': '/dashboard/inventory/#incoming-deliveries'
            })
        
        # For regular form submissions
        messages.success(request, success_msg)
        return redirect('/dashboard/inventory/#incoming-deliveries')
        
    except PurchaseOrder.DoesNotExist:
        error_msg = 'Purchase order not found.'
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'error': error_msg}, status=404)
        messages.error(request, error_msg)
        return redirect('inventory_dashboard')
    except Exception as e:
        logger.error(f"Error marking PO as delivered: {str(e)}")
        error_msg = f'Error marking as delivered: {str(e)}'
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'error': error_msg}, status=500)
        messages.error(request, error_msg)
        return redirect('inventory_dashboard')


def submit_receiving_report(request, po_id):
    DEBUG_MODE = True  # Set to False to disable all debug prints
    
    if DEBUG_MODE:
        print(f"\n{'='*60}")
        print(f"DEBUG: submit_receiving_report called")
        print(f"DEBUG: po_id from URL: {po_id}")
        print(f"DEBUG: Request method: {request.method}")
        print(f"{'='*60}")
    
    if request.method != 'POST':
        if DEBUG_MODE:
            print("DEBUG: Not a POST request, redirecting")
        return redirect('inventory_dashboard')
    
    employee_id = request.session.get("employee_id")
    if DEBUG_MODE:
        print(f"DEBUG: Employee ID from session: {employee_id}")
    
    if not employee_id:
        if DEBUG_MODE:
            print("DEBUG: No employee ID, redirecting to login")
        return redirect('login')
    
    try:
        employee = Employee.objects.get(employee_id=employee_id)
        if DEBUG_MODE:
            print(f"DEBUG: Employee found: {employee.first_name} {employee.last_name}")
            print(f"DEBUG: Employee branch: {employee.branch.name if employee.branch else 'None'}")
            print(f"DEBUG: Employee branch ID: {employee.branch.branch_id if employee.branch else 'None'}")
        
        # Debug: Check ALL POs with this ID first
        if DEBUG_MODE:
            all_pos_with_id = PurchaseOrder.objects.filter(po_id=po_id)
            print(f"DEBUG: Total POs with ID {po_id}: {all_pos_with_id.count()}")
            
            for po in all_pos_with_id:
                print(f"DEBUG: PO #{po.po_id} - Branch: {po.branch.name} (ID: {po.branch.branch_id}) - Status: {po.status}")
            
            # Now try the exact query
            print(f"\nDEBUG: Trying exact query: PurchaseOrder.objects.get(po_id={po_id}, branch={employee.branch})")
        
        try:
            po = PurchaseOrder.objects.get(po_id=po_id, branch=employee.branch)
            if DEBUG_MODE:
                print(f"DEBUG: SUCCESS! Found PO #{po.po_id} in employee's branch")
                print(f"DEBUG: PO Status: {po.status}")
                print(f"DEBUG: PO Branch: {po.branch.name} (ID: {po.branch.branch_id})")
        except PurchaseOrder.DoesNotExist:
            if DEBUG_MODE:
                print(f"DEBUG: ERROR! PO #{po_id} not found in branch '{employee.branch.name}'")
                print(f"DEBUG: Check if branch IDs match:")
                print(f"  - Employee branch ID: {employee.branch.branch_id}")
                all_pos = PurchaseOrder.objects.filter(po_id=po_id)
                branch_ids = [po.branch.branch_id for po in all_pos]
                print(f"  - PO branch IDs: {branch_ids}")
            raise
        
        # Check if inspection already exists for this PO
        existing_inspection = ReceivingInspection.objects.filter(purchase_order=po).first()
        if existing_inspection:
            if DEBUG_MODE:
                print(f"DEBUG: Inspection already exists: {existing_inspection.inspection_id}")
            return JsonResponse({
                'success': False, 
                'error': 'A receiving inspection already exists for this purchase order.'
            })
        
        if DEBUG_MODE:
            print("DEBUG: No existing inspection found, proceeding...")
        
        # Create receiving inspection record
        inspection = ReceivingInspection.objects.create(
            purchase_order=po,
            inspected_by=employee,
            status='submitted',
            notes=request.POST.get('inspection_notes', '')
        )
        
        # Process each item from the form
        items_data = json.loads(request.POST.get('items_data', '[]'))
        if DEBUG_MODE:
            print(f"DEBUG: Processing {len(items_data)} items")
            print(f"DEBUG: Items data: {items_data}")
        
        return_items = []
        total_accepted = 0
        total_returned = 0
        
        for item_data in items_data:
            po_item = PurchaseOrderItem.objects.get(
                po_item_id=item_data['po_item_id'],
                purchase_order=po
            )
            
            if DEBUG_MODE:
                print(f"DEBUG: Processing item: {po_item.item.name}, PO Item ID: {item_data['po_item_id']}")
            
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
                if DEBUG_MODE:
                    print(f"DEBUG: Validation failed - Return quantity ({return_qty}) exceeds delivered ({delivered_qty})")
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
            if DEBUG_MODE:
                print(f"DEBUG: Generating return slip for {len(return_items)} items")
            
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
            if DEBUG_MODE:
                print(f"DEBUG: Created return slip: {return_slip_number}")
            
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
        if DEBUG_MODE:
            print(f"DEBUG: Updated PO #{po.po_id} status to: {po.status}")
        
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
        
        if DEBUG_MODE:
            print(f"DEBUG: Successfully submitted receiving report for PO #{po.po_id}")
            print(f"DEBUG: Accepted: {total_accepted}, Returned: {total_returned}")
            if return_slip_generated:
                print(f"DEBUG: Return slip generated: {return_slip_number}")
        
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
        
    except PurchaseOrder.DoesNotExist as e:
        if DEBUG_MODE:
            print(f"DEBUG: PurchaseOrder.DoesNotExist exception: {e}")
            import traceback
            print(f"DEBUG: Traceback:\n{traceback.format_exc()}")
        error_msg = 'Purchase order not found.'
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'error': error_msg})
        else:
            messages.error(request, error_msg)
    except Exception as e:
        if DEBUG_MODE:
            print(f"DEBUG: Unexpected error: {type(e).__name__}: {e}")
            import traceback
            print(f"DEBUG: Traceback:\n{traceback.format_exc()}")
        logger.error(f"Error submitting receiving report: {str(e)}")
        error_msg = f'Error submitting receiving report: {str(e)}'
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'error': error_msg})
        else:
            messages.error(request, error_msg)
    
    return redirect('inventory_dashboard')

def inventory_create_requisition(request):
    """Create requisition specifically for inventory officers"""
    if request.method == 'POST':
        try:
            # Get employee from session
            employee_id = request.session.get('employee_id')
            if not employee_id:
                messages.error(request, 'Please log in to create a requisition.')
                print("No employee ID in session. Redirecting to login.")
                return redirect('login')
                
            employee = Employee.objects.get(employee_id=employee_id)
            print(f"Inventory Officer: {employee.first_name} {employee.last_name} (ID: {employee_id})")

            # Extract form data
            title = request.POST.get('title', '').strip()
            description = request.POST.get('description', '').strip()
            priority_level = request.POST.get('priority_level', '').strip()
            needed_by = request.POST.get('needed_by')
            requisition_type = request.POST.get('type', 'IN')

            print(f"Inventory Requisition Form Data - Title: {title}, Description: {description}, Priority: {priority_level}, Needed by: {needed_by}, Type: {requisition_type}")

            # Validate required fields
            if not title or not description or not needed_by or not priority_level:
                messages.error(request, 'All required fields must be filled.')
                print("Validation failed. Missing required fields.")
                return redirect('inventory_dashboard')
            
            # Create Requisition record - REMOVE 'notes' parameter
            requisition = Requisition.objects.create(
                branch=employee.branch,
                requested_by=employee,
                title=title,
                remarks=description,  # Use remarks instead of notes
                priority_level=priority_level,
                needed_by=needed_by,
                requisition_type=requisition_type,
                status='Pending',
                created_at=timezone.now(),
                total_cost=0.00,
                # Remove the notes parameter - it doesn't exist in the model
                # If you need to store this info, add it to remarks
            )
            print(f"Inventory Requisition created with ID: {requisition.requisition_id}")

            # Extract item details
            item_ids = request.POST.getlist('item_id[]')
            quantities = request.POST.getlist('quantity[]')
            specifications = request.POST.getlist('specifications[]')
            unit_costs = request.POST.getlist('unit_cost[]')
            supplier_ids = request.POST.getlist('supplier_id[]')

            print(f"Inventory Items received: {item_ids}")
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

                    quantity_int = int(quantity)
                    
                    # DEBUG LOG
                    print(f"INVENTORY DEBUG: Processing item {item.name} (ID: {item_id}), quantity: {quantity_int}, requisition type: {requisition_type}")
                    
                    # Stock validation - inventory officers have special consideration
                    if requisition_type == 'OUT':  # Only check stock for Stock Out requisitions
                        inventory = item.inventories.filter(branch=employee.branch).first()
                        stock_on_hand = inventory.stock_on_hand if inventory else 0
                        
                        print(f"INVENTORY DEBUG: OUT requisition - checking stock. Stock on hand: {stock_on_hand}, requested: {quantity_int}")

                        if quantity_int > stock_on_hand:
                            # For inventory officers, we allow the request but add a warning
                            messages.warning(
                                request,
                                f"⚠️ Inventory Alert: Requested {quantity_int} of {item.name} but only {stock_on_hand} available in inventory. The requisition will still be submitted for approval."
                            )
                            print(f"INVENTORY: Warning - requested {quantity_int}, stock {stock_on_hand} - but allowing submission")
                        else:
                            print(f"INVENTORY DEBUG: Stock check passed for OUT requisition")
                    else:
                        # For IN requisitions, no stock check needed
                        print(f"INVENTORY DEBUG: IN requisition - no stock check needed for {item.name}")
                    
                    # Find supplier for this item
                    if supplier_id:
                        try:
                            supplier_item = SupplierItem.objects.get(
                                supplier_id=supplier_id,
                                item=item,
                                is_active=True
                            )
                            supplier = supplier_item.supplier
                            unit_cost = float(supplier_item.unit_cost)
                            print(f"INVENTORY DEBUG: Using specific supplier {supplier.name} for item {item.name}")
                        except SupplierItem.DoesNotExist:
                            print(f"INVENTORY: Supplier with ID {supplier_id} does not supply item '{item.name}' - looking for alternative")
                            supplier_item = SupplierItem.objects.filter(item=item, is_active=True).first()
                            if supplier_item:
                                supplier = supplier_item.supplier
                                unit_cost = float(supplier_item.unit_cost)
                                print(f"INVENTORY DEBUG: Using alternative supplier {supplier.name}")
                    else:
                        # No specific supplier selected, find the first active supplier for this item
                        supplier_item = SupplierItem.objects.filter(item=item, is_active=True).first()
                        if supplier_item:
                            supplier = supplier_item.supplier
                            unit_cost = float(supplier_item.unit_cost)
                            print(f"INVENTORY DEBUG: Using default supplier {supplier.name}")
                        else:
                            print(f"INVENTORY DEBUG: No active supplier found for item {item.name}")

                    # Override unit cost if provided in form (optional)
                    if i < len(unit_costs) and unit_costs[i]:
                        try:
                            unit_cost = float(unit_costs[i])
                            print(f"INVENTORY DEBUG: Using form-provided unit cost: {unit_cost}")
                        except ValueError:
                            print(f"INVENTORY DEBUG: Invalid unit cost provided, using supplier/item unit cost")

                    # Calculate item total
                    item_total_cost = unit_cost * quantity_int
                    total_cost += item_total_cost

                    # Create RequisitionItem
                    RequisitionItem.objects.create(
                        requisition=requisition,
                        item=item,
                        supplier=supplier,
                        quantity_requested=quantity_int,
                        remarks=specifications[i] if i < len(specifications) else ''
                    )

                    print(f"INVENTORY: Added Item - ID: {item.item_id}, Name: {item.name}, Quantity: {quantity_int}, Supplier: {supplier.name if supplier else 'None'}, Unit cost: {unit_cost}, Total cost: {item_total_cost}")
                    items_created += 1

                except Item.DoesNotExist:
                    messages.warning(request, f'Item with ID {item_id} not found.')
                    print(f"INVENTORY: Item with ID {item_id} not found. Skipping.")
                    continue
                except ValueError as e:
                    messages.warning(request, f'Invalid quantity for item: {e}')
                    print(f"INVENTORY: Invalid quantity for item at index {i}: {e}")
                    continue
                except Exception as e:
                    print(f"INVENTORY: Error processing item {item_id}: {str(e)}")
                    continue
            
            # Check if any valid items were added
            if items_created == 0:
                requisition.delete()
                messages.error(request, 'No valid items were added to the requisition.')
                print("INVENTORY: No valid items were added. Requisition deleted.")
                return redirect('inventory_dashboard')
            
            # Update total cost
            requisition.total_cost = total_cost
            requisition.save()
            print(f"INVENTORY: Requisition total cost updated: {total_cost}")
            print(f"INVENTORY: Requisition type: {requisition_type}")
            print(f"INVENTORY: Total items created: {items_created}")

            # Add the note to remarks instead
            original_remarks = requisition.remarks
            requisition.remarks = f"{original_remarks}\n\n[Created by Inventory Officer from inventory dashboard]"
            requisition.save()

            # Log activity for inventory officer
            from ..models import Activity
            Activity.objects.create(
                actor_employee=employee,
                verb="Created",
                description=f"Inventory Officer {employee.first_name} {employee.last_name} created requisition #{requisition.requisition_id} with {items_created} items"
            )

            messages.success(
                request,
                f'✅ Inventory Requisition #{requisition.requisition_id} submitted successfully with {items_created} items! Total cost: ${total_cost:.2f}'
            )
            print(f"INVENTORY: Requisition #{requisition.requisition_id} successfully submitted with {items_created} items.")
            return redirect('inventory_dashboard')
        
        except Employee.DoesNotExist:
            messages.error(request, 'Employee profile not found.')
            print("INVENTORY: Employee profile not found. Redirecting to login.")
            return redirect('login')
        except Exception as e:
            logger.error(f"INVENTORY: Error creating requisition: {str(e)}", exc_info=True)
            messages.error(request, f'Error creating requisition: {str(e)}')
            print(f"INVENTORY: Error creating requisition: {str(e)}")
            return redirect('inventory_dashboard')
    
    # If not POST, redirect to inventory dashboard
    return redirect('inventory_dashboard')