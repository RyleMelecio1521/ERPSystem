import logging
from django.db import IntegrityError
from django.shortcuts import render, redirect, get_object_or_404
from ..models import (
    Employee, Branch, Activity, Category, Item, Inventory,
    Requisition, RequisitionItem, ReturnSlip, Supplier, SupplierItem,
    StockOverrideRequest, PurchaseOrder, PurchaseOrderItem,
    PurchaseOrderPDF, DeliveryReceipt, POLog, ReceivingInspection, ReceivingInspectionItem
)
from django.contrib import messages
from django.db import models
from django.db.models import Exists, OuterRef
from django.utils import timezone
from io import BytesIO
from django.core.files.base import ContentFile
from reportlab.pdfgen import canvas
from reportlab.platypus import Table, TableStyle
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from django.core.mail import EmailMessage
from django.template.loader import render_to_string
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.http import HttpResponse
import json
from django.db import transaction

import pandas as pd
import numpy as np
from datetime import timedelta
from sklearn.linear_model import LinearRegression


logger = logging.getLogger(__name__)

# -------------------------
# Helper utilities
# -------------------------
def generate_po_pdf(po):
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    # ---------------------
    # PO Header
    # ---------------------
    c.setFont("Helvetica-Bold", 18)
    c.drawString(180, height - 80, "PURCHASE ORDER")

    c.setFont("Helvetica", 12)
    c.drawString(50, height - 130, f"PO Number: {po.po_id}")
    c.drawString(50, height - 150, f"Supplier: {po.supplier.name}")
    c.drawString(50, height - 170, f"Branch: {po.branch.name}")
    c.drawString(50, height - 190, f"PO Date: {po.created_at.strftime('%Y-%m-%d')}")
    c.drawString(50, height - 210, f"Status: {po.status}")
    
    # CHANGED: Handle multiple requisitions
    if po.requisitions.exists():
        requisition_ids = ", ".join([f"#{req.requisition_id}" for req in po.requisitions.all()])
        c.drawString(50, height - 230, f"From Requisitions: {requisition_ids}")
    else:
        c.drawString(50, height - 230, "No requisition linked")
    
    c.drawString(50, height - 250, f"Remarks: {po.remarks or ''}")

    # ---------------------
    # Items Table
    # ---------------------
    items = po.items.all()
    data = [["Item", "Quantity", "Unit Cost", "Total Cost"]]

    for item in items:
        data.append([
            item.item.name,
            str(item.quantity_ordered),
            f"{item.unit_cost:.2f}",
            f"{item.total_cost:.2f}"
        ])

    if len(data) == 1:
        data.append(["No items", "-", "-", "-"])  # fallback if no items

    table = Table(data, colWidths=[220, 80, 80, 80])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.lightgrey),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
        ('ALIGN', (1,1), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,0), 12),
        ('FONTSIZE', (0,1), (-1,-1), 11),
    ]))

    table_height = 20 * len(data)
    table.wrapOn(c, width, height)
    table.drawOn(c, 50, height - 260 - table_height)

    # ---------------------
    # Total Amount
    # ---------------------
    total_amount = sum([item.total_cost for item in items])
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, height - 280 - table_height, f"TOTAL AMOUNT: {total_amount:.2f}")

    # ---------------------
    # Finish PDF
    # ---------------------
    c.showPage()
    c.save()

    buffer.seek(0)
    file_name = f"PO_{po.po_id}.pdf"
    return ContentFile(buffer.read(), name=file_name)

def view_po_pdf(request, po_id):
    """View to display PO PDF - serves the exact PDF that was sent to supplier"""
    print(f"DEBUG: view_po_pdf called with po_id: {po_id}")
    
    try:
        po = get_object_or_404(PurchaseOrder, po_id=po_id)
        
        # Check employee access
        employee_id = request.session.get('employee_id')
        if employee_id:
            try:
                employee = Employee.objects.get(employee_id=employee_id)
                # Check if employee has access to this PO
                if po.branch != employee.branch:
                    return HttpResponse("Access denied", status=403)
            except Employee.DoesNotExist:
                return HttpResponse("Employee not found", status=403)
        
        # Check if PDF exists in PurchaseOrderPDF
        po_pdf = PurchaseOrderPDF.objects.filter(po=po).first()
        
        if po_pdf and po_pdf.pdf_file:
            try:
                # Serve the existing PDF file that was sent to supplier
                pdf_content = po_pdf.pdf_file.read()
                
                # Create response with proper headers
                response = HttpResponse(pdf_content, content_type='application/pdf')
                response['Content-Disposition'] = f'inline; filename="PO_{po.po_id}.pdf"'
                
                # IMPORTANT: Allow iframe embedding
                # Remove or override the default X-Frame-Options
                response['X-Frame-Options'] = 'SAMEORIGIN'
                
                print("DEBUG: Successfully serving existing PDF with iframe-friendly headers")
                return response
                
            except Exception as e:
                print(f"DEBUG: Error reading existing PDF: {e}")
                # If reading fails, generate a new one
                return generate_fallback_pdf(po)
        else:
            # No PDF record exists, generate one on the fly
            print("DEBUG: No PDF record found, generating new PDF")
            return generate_fallback_pdf(po)
            
    except PurchaseOrder.DoesNotExist:
        return HttpResponse("Purchase order not found", status=404)
    except Exception as e:
        print(f"DEBUG: Error in view_po_pdf: {e}")
        import traceback
        print(f"DEBUG: Traceback: {traceback.format_exc()}")
        return HttpResponse(f"Error generating PDF: {str(e)}", status=500)

def generate_fallback_pdf(po):
    """Generate PDF on the fly with proper headers"""
    pdf_content = generate_po_pdf(po)
    pdf_bytes = pdf_content.read()
    
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="PO_{po.po_id}.pdf"'
    
    # IMPORTANT: Allow iframe embedding
    response['X-Frame-Options'] = 'SAMEORIGIN'
    
    return response

def send_po_email(po):
    # Render email HTML
    html_content = render_to_string('main/po_email.html', {
        'supplier_name': po.supplier.name,
        'po_id': po.po_id,
        'remarks': po.remarks,
        'company_name': 'SOLERA',
        'company_email': 'rylemelecio7894@gmail.com',
    })

    # Generate PDF
    pdf_file = generate_po_pdf(po)

    # Create email
    email = EmailMessage(
        subject=f'Purchase Order #{po.po_id}',
        body=html_content,
        from_email='rylemelecio7894@gmail.com',
        to=[po.supplier.email],
    )
    email.content_subtype = 'html'  # render HTML body

    # Attach PDF
    email.attach(pdf_file.name, pdf_file.read(), 'application/pdf')
    # Send email
    try:
        email.send()
        print(f"[SUCCESS] PO #{po.po_id} sent to {po.supplier.email}")
    except Exception as e:
        print(f"[ERROR] Failed to send PO #{po.po_id} to {po.supplier.email}: {e}")

@csrf_exempt
def po_details_api(request, po_id):
    """API endpoint to get detailed PO information"""
    try:
        # Get the purchase order with all related data
        po = PurchaseOrder.objects.select_related(
            'supplier', 'branch', 'created_by'
        ).prefetch_related(
            'items__item',
            'requisitions',  # CHANGED: from 'requisition' to 'requisitions'
            'delivery_receipts__received_by'  # Include received_by relationship
        ).get(po_id=po_id)
        
        # Serialize the PO data
        po_data = {
            'po_id': po.po_id,
            'status': po.status,
            'total_amount': float(po.total_amount),
            'remarks': po.remarks,
            'created_at': po.created_at.isoformat(),
            'expected_delivery_date': po.expected_delivery_date.isoformat() if po.expected_delivery_date else None,
            'payment_terms': po.payment_terms,
            'delivery_address': po.delivery_address,
            'shipping_method': po.shipping_method,
            'po_notes': po.po_notes,
            'supplier': {
                'name': po.supplier.name,
                'contact_person': po.supplier.contact_person,
                'email': po.supplier.email,
                'phone_number': po.supplier.phone_number,
                'address': po.supplier.address,
            },
            'branch': {
                'name': po.branch.name,
                'location': po.branch.location,
            },
            'created_by': {
                'first_name': po.created_by.first_name,
                'last_name': po.created_by.last_name,
            },
            # CHANGED: Handle multiple requisitions instead of single
            'requisitions': [
                {
                    'requisition_id': req.requisition_id,
                    'title': req.title,
                }
                for req in po.requisitions.all()
            ],
            'items': [
                {
                    'po_item_id': item.po_item_id,
                    'item': {
                        'name': item.item.name,
                        'description': item.item.description,
                        'unit': item.item.unit,
                    },
                    'quantity_ordered': item.quantity_ordered,
                    'unit_cost': float(item.unit_cost),
                    'total_cost': float(item.total_cost),
                }
                for item in po.items.all()
            ],
            'delivery_receipts': [
                {
                    'dr_number': dr.dr_number,
                    'delivery_date': dr.delivery_date.isoformat() if dr.delivery_date else None,
                    'shipping_cost': float(dr.shipping_cost) if dr.shipping_cost else None,
                    'reference_number': dr.reference_number,
                    'attached_file': dr.attached_file.url if dr.attached_file else None,
                    'received_by': {
                        'first_name': dr.received_by.first_name,
                        'last_name': dr.received_by.last_name,
                    } if dr.received_by else None,
                    'created_at': dr.created_at.isoformat() if dr.created_at else None,
                }
                for dr in po.delivery_receipts.all()
            ]
        }
        
        return JsonResponse(po_data)
        
    except PurchaseOrder.DoesNotExist:
        return JsonResponse({'error': 'Purchase order not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

def get_employee_from_session(request):
    """
    Return (employee_or_none, branch_name_or_unknown).
    Centralized session -> Employee lookup with safe fallback.
    """
    employee = None
    branch_name = "Unknown"
    employee_id = request.session.get("employee_id")
    if not employee_id:
        return None, branch_name

    try:
        employee = Employee.objects.get(employee_id=employee_id)
        branch_name = employee.branch.name if employee.branch else branch_name
    except Employee.DoesNotExist:
        employee = None
    return employee, branch_name


def check_stock_availability(requisition):
    """Check if there's enough stock for a stock out requisition"""
    if requisition.requisition_type != 'OUT':
        return True, []  # Stock In requisitions always have "enough" stock
    
    insufficient_items = []
    
    for req_item in requisition.items.all():
        try:
            inventory = Inventory.objects.filter(
                item=req_item.item,
                branch=requisition.branch
            ).first()
            
            if not inventory or inventory.stock_on_hand < req_item.quantity_requested:
                insufficient_items.append({
                    'item_name': req_item.item.name,
                    'requested': req_item.quantity_requested,
                    'available': inventory.stock_on_hand if inventory else 0
                })
        except Exception as e:
            logger.error(f"Error checking stock for item {req_item.item.name}: {e}")
            insufficient_items.append({
                'item_name': req_item.item.name,
                'requested': req_item.quantity_requested,
                'available': 0,
                'error': str(e)
            })
    
    return len(insufficient_items) == 0, insufficient_items

def build_pending_approvals():
    """
    Build a dictionary of pending items/overrides/requisitions/purchase_orders
    used by a few admin views.
    """
    # UPDATED: Include supplier items and related data in the query
    pending_items = Item.objects.filter(status="Pending") \
        .select_related('created_by', 'category', 'branch') \
        .prefetch_related(
            'inventories',
            'inventories__branch',
            'supplier_items',
            'supplier_items__supplier'
        )
    
    pending_overrides = StockOverrideRequest.objects.filter(status='Pending') \
        .select_related('inventory', 'inventory__branch', 'inventory__item', 'requested_by')

    # SEPARATE REQUISITIONS BY TYPE
    pending_requisition_stock_in = (
        Requisition.objects.filter(
            status="Pending", 
            is_deleted=False,
            requisition_type='IN'  # Stock In requisitions
        )
        .select_related("requested_by", "branch", "approved_by", "deleted_by")
        .prefetch_related("items__item", "items__supplier")
    )

    pending_requisition_stock_out_raw = (
        Requisition.objects.filter(
            status="Pending_Superadmin_Approval",  # Stock Out that need superadmin approval
            is_deleted=False,
            requisition_type='OUT'  # Stock Out requisitions
        )
        .select_related("requested_by", "branch", "approved_by", "deleted_by")
        .prefetch_related("items__item", "items__supplier")
    )
    
    # Check stock availability for each stock out requisition
    stock_out_with_availability = []
    for req in pending_requisition_stock_out_raw:
        has_enough_stock, insufficient_items = check_stock_availability(req)
        stock_out_with_availability.append({
            'requisition': req,  # This is the actual requisition object
            'has_enough_stock': has_enough_stock,
            'insufficient_items': insufficient_items
        })

    pending_purchase_orders = PurchaseOrder.objects.filter(status='Pending') \
        .select_related('supplier', 'branch', 'created_by') \
        .prefetch_related('items__item', 'requisitions')
    
    pending_receiving_approvals = ReceivingInspection.objects.filter(
        status='submitted'
    ).select_related('purchase_order', 'purchase_order__supplier', 'purchase_order__branch', 'inspected_by') \
     .prefetch_related('items', 'items__po_item', 'items__po_item__item')
    
    pending_return_slip_approvals = ReturnSlip.objects.filter(
        status='pending'
    ).select_related('purchase_order', 'purchase_order__supplier', 'purchase_order__branch', 'created_by') \
     .prefetch_related('items', 'items__inspection_item', 'items__inspection_item__po_item__item')

    return {
        "items": pending_items,
        "overrides": pending_overrides,
        "requisitions_stock_in": pending_requisition_stock_in,
        "requisitions_stock_out": stock_out_with_availability,  # Updated with availability info
        "purchase_orders": pending_purchase_orders,
        "receiving_approvals": pending_receiving_approvals,
        "return_slip_approvals": pending_return_slip_approvals,
    }

def superadmin_dashboard(request):
    employee, branch_name = get_employee_from_session(request)
    role = employee.role if employee else None

    DEPARTMENT_CHOICES = [
        ('Inventory', 'Inventory'),
        ('Purchasing', 'Purchasing'),
        ('HR', 'HR'),
        ('Accounting', 'Accounting'),
        ('IT', 'IT'),
    ]

    if request.method == "POST":
        action = request.POST.get("action")
        
        # -------------------
        # REQUISITION APPROVAL - COMPLETELY UPDATED FOR STOCK OUT
        # -------------------
        requisition_id = request.POST.get("requisition_id")
        if requisition_id:
            try:
                with transaction.atomic():  # Use transaction to ensure data consistency
                    requisition = get_object_or_404(Requisition, requisition_id=requisition_id)

                    # Determine if this is a stock out requisition
                    is_stock_out = requisition.requisition_type == 'OUT'
                    
                    if action == "approve":
                        if is_stock_out:
                            # For stock out requisitions, approve them fully
                            requisition.status = "Approved"
                            
                            # Track successful deductions
                            deductions_made = []
                            insufficient_stock_items = []
                            
                            # Deduct from inventory when approving stock out
                            for req_item in requisition.items.all():
                                try:
                                    # Get the inventory for this item in the requisition's branch
                                    inventory = Inventory.objects.filter(
                                        item=req_item.item,
                                        branch=requisition.branch
                                    ).first()
                                    
                                    if inventory:
                                        # Check if enough stock exists
                                        if inventory.stock_on_hand >= req_item.quantity_requested:
                                            # Save old quantity for logging
                                            old_stock = inventory.stock_on_hand
                                            
                                            # Deduct the requested quantity from inventory
                                            inventory.stock_on_hand -= req_item.quantity_requested
                                            inventory.quantity -= req_item.quantity_requested  # Also update quantity field
                                            inventory.updated_at = timezone.now()
                                            inventory.save()
                                            
                                            # Log the inventory deduction
                                            Activity.objects.create(
                                                actor_employee=employee,
                                                verb="Deducted",
                                                description=f"Stock Out: {req_item.quantity_requested} of {req_item.item.name} deducted. Old: {old_stock}, New: {inventory.stock_on_hand}"
                                            )
                                            
                                            deductions_made.append(f"{req_item.item.name}: {req_item.quantity_requested} units")
                                            
                                        else:
                                            insufficient_stock_items.append({
                                                'item': req_item.item.name,
                                                'requested': req_item.quantity_requested,
                                                'available': inventory.stock_on_hand
                                            })
                                    else:
                                        # If no inventory exists, this is an error for stock out
                                        insufficient_stock_items.append({
                                            'item': req_item.item.name,
                                            'requested': req_item.quantity_requested,
                                            'available': 0,
                                            'message': 'No inventory record found'
                                        })
                                        
                                except Exception as e:
                                    # Log any errors but continue with other items
                                    logger.error(f"Error deducting inventory for item {req_item.item.name}: {e}")
                                    insufficient_stock_items.append({
                                        'item': req_item.item.name,
                                        'requested': req_item.quantity_requested,
                                        'error': str(e)
                                    })
                            
                            # Check if we have any insufficient stock items
                            if insufficient_stock_items:
                                error_messages = []
                                for item in insufficient_stock_items:
                                    if 'error' in item:
                                        error_messages.append(f"{item['item']}: {item['error']}")
                                    elif 'message' in item:
                                        error_messages.append(f"{item['item']}: {item['message']}")
                                    else:
                                        error_messages.append(f"{item['item']}: Requested {item['requested']}, Available {item['available']}")
                                
                                # If ALL items have insufficient stock, reject the approval
                                if len(insufficient_stock_items) == len(requisition.items.all()):
                                    messages.error(request, f"Cannot approve Stock Out requisition: Insufficient stock for all items. {', '.join(error_messages)}")
                                    return redirect("superadmin_dashboard")
                                else:
                                    # Some items deducted successfully, others failed
                                    success_msg = f"Partially approved Stock Out requisition. Deducted: {', '.join(deductions_made)}"
                                    warning_msg = f"Could not deduct: {', '.join(error_messages)}"
                                    messages.warning(request, f"{success_msg}. {warning_msg}")
                            
                            else:
                                # All deductions successful
                                if deductions_made:
                                    messages.success(request, f"Stock Out requisition approved! Inventory deducted: {', '.join(deductions_made)}")
                                else:
                                    messages.success(request, "Stock Out requisition approved! (No inventory adjustments needed)")
                                        
                        else:
                            # For stock in requisitions, approve normally
                            requisition.status = "Approved"
                        
                        requisition.approved_by = employee
                        requisition.approved_at = timezone.now()
                        requisition.save()
                            
                    elif action == "reject":
                        requisition.status = "Rejected"
                        requisition.approved_by = employee
                        requisition.approved_at = timezone.now()
                        requisition.save()
                        
                        if is_stock_out:
                            # Log rejection of stock out specifically
                            Activity.objects.create(
                                actor_employee=employee,
                                verb="Rejected",
                                description=f"Super Admin {employee.first_name} {employee.last_name} rejected Stock Out requisition #{requisition_id}"
                            )

                    # Log activity for both approve and reject
                    activity_verb = "Approved" if action == "approve" else "Rejected"
                    Activity.objects.create(
                        actor_employee=employee,
                        verb=activity_verb,
                        description=f"Super Admin {employee.first_name} {employee.last_name} {action}d requisition #{requisition_id} ({requisition.get_requisition_type_display()})"
                    )
                    
                    # Show appropriate success message
                    if action == "approve":
                        if is_stock_out and 'deductions_made' in locals() and deductions_made:
                            # Message already set above
                            pass
                        elif is_stock_out and 'insufficient_stock_items' in locals() and insufficient_stock_items:
                            # Message already set above
                            pass
                        else:
                            messages.success(request, f"Requisition #{requisition_id} ({requisition.get_requisition_type_display()}) approved successfully!")
                    else:
                        messages.success(request, f"Requisition #{requisition_id} ({requisition.get_requisition_type_display()}) rejected.")
                    
                    return redirect("superadmin_dashboard")
                    
            except Exception as e:
                logger.exception(f"Error processing requisition approval: {e}")
                messages.error(request, f"Error processing requisition: {str(e)}")
                return redirect("superadmin_dashboard")

        # -------------------
        # PURCHASE ORDER APPROVAL (with PDF) - UPDATED
        # -------------------
        po_id = request.POST.get("po_id")
        if po_id:
            po = get_object_or_404(PurchaseOrder, pk=po_id)
            if action == "approve":
                # CHANGE: Set status to 'sent_to_supplier' instead of 'Approved'
                po.status = "sent_to_supplier"  # This is the key change
                po.approved_by = employee
                po.approved_at = timezone.now()
                po.save()

                # Generate PDF and save to database
                pdf_content = generate_po_pdf(po)
                po_pdf = PurchaseOrderPDF.objects.create(po=po, pdf_file=pdf_content)
                send_po_email(po)

                print(f"PDF saved for PO #{po.po_id}, file name: {po_pdf.pdf_file.name}")
                print("Saved PDF path:", po_pdf.pdf_file.path)
                messages.success(request, f"Purchase Order #{po.po_id} approved and sent to supplier!")
            elif action == "reject":
                po.status = "Rejected"
                po.approved_by = employee
                po.approved_at = timezone.now()
                po.save()
                messages.success(request, f"Purchase Order #{po.po_id} rejected.")
            return redirect("superadmin_dashboard")

        # -------------------
        # ITEM APPROVAL
        # -------------------
        item_id = request.POST.get("item_id")
        if item_id:
            item = get_object_or_404(Item, pk=item_id)
            if action == "approve":
                item.status = "Approved"
                item.is_active = True
            elif action == "reject":
                item.status = "Rejected"
            item.save()
            messages.success(request, f"Item '{item.name}' has been {action}d successfully.")
            return redirect("superadmin_dashboard")

        # -------------------
        # STOCK OVERRIDE APPROVAL
        # -------------------
        override_id = request.POST.get("override_id")
        if override_id:
            override = get_object_or_404(StockOverrideRequest, pk=override_id)
            if action == "approve":
                override.status = "Approved"
                override.inventory.stock_on_hand = override.new_quantity
                override.inventory.save()
            elif action == "reject":
                override.status = "Rejected"
            override.save()
            messages.success(request, f"Stock override for '{override.inventory.item.name}' has been {action}d.")
            return redirect("superadmin_dashboard")

        # -------------------
        # RECEIVING APPROVAL
        # -------------------
        inspection_id = request.POST.get("inspection_id")
        if inspection_id and action in ["approve_receiving", "reject_receiving"]:
            inspection = get_object_or_404(ReceivingInspection, inspection_id=inspection_id)
            
            if action == "approve_receiving":
                # Update inspection status
                inspection.status = 'approved'
                inspection.save()
                
                # Update inventory for each accepted item
                for inspection_item in inspection.items.all():
                    if inspection_item.accepted_quantity > 0:
                        try:
                            # Get or create inventory record
                            inventory, created = Inventory.objects.get_or_create(
                                item=inspection_item.po_item.item,
                                branch=inspection.purchase_order.branch,
                                defaults={
                                    'quantity': inspection_item.accepted_quantity,
                                    'stock_on_hand': inspection_item.accepted_quantity
                                }
                            )
                            if not created:
                                # Update existing inventory
                                inventory.quantity += inspection_item.accepted_quantity
                                inventory.stock_on_hand += inspection_item.accepted_quantity
                                inventory.save()
                                print(f"DEBUG: Updated inventory for {inventory.item.name} - added {inspection_item.accepted_quantity}, new total: {inventory.stock_on_hand}")
                            
                            # Log the inventory update
                            Activity.objects.create(
                                actor_employee=employee,
                                verb="Received",
                                description=f"Received {inspection_item.accepted_quantity} of {inspection_item.po_item.item.name} into inventory"
                            )
                            
                        except Exception as e:
                            print(f"ERROR: Failed to update inventory for inspection item {inspection_item.id}: {e}")
                            messages.warning(request, f"Failed to update inventory for one item: {e}")
                
                # Update PO status based on receipt
                po = inspection.purchase_order
                
                # Calculate totals
                total_accepted = sum(item.accepted_quantity for item in inspection.items.all())
                total_ordered = sum(item.ordered_quantity for item in inspection.items.all())
                
                if total_accepted == total_ordered:
                    po.status = 'fully_received'
                    # Update all linked requisitions
                    if po.requisitions.exists():
                        for req in po.requisitions.all():
                            req.status = 'Fulfilled'
                            req.save()
                elif total_accepted > 0:
                    po.status = 'partially_received'
                else:
                    po.status = 'awaiting_receiving_approval'
                
                po.save()
                
                messages.success(request, f"Receiving inspection approved! Inventory updated for {total_accepted} items.")
                
            elif action == "reject_receiving":
                inspection.status = 'rejected'
                inspection.save()
                messages.success(request, f"Receiving inspection rejected.")
            
            return redirect("superadmin_dashboard")

        # -------------------
        # RETURN SLIP APPROVAL - UPDATED WITH INVENTORY ADJUSTMENT
        # -------------------
        return_slip_id = request.POST.get("return_slip_id")
        if return_slip_id and action in ["approve_return_slip", "reject_return_slip"]:
            return_slip = get_object_or_404(ReturnSlip, return_slip_id=return_slip_id)
            
            if action == "approve_return_slip":
                return_slip.status = 'approved'
                return_slip.approved_by = employee
                return_slip.approved_date = timezone.now()
                return_slip.save()
                
                # Update inventory for returned items (deduct from stock)
                for return_item in return_slip.items.all():
                    try:
                        inventory = Inventory.objects.get(
                            item=return_item.inspection_item.po_item.item,
                            branch=return_slip.purchase_order.branch
                        )
                        # Deduct returned quantity from inventory
                        if inventory.stock_on_hand >= return_item.quantity:
                            inventory.stock_on_hand -= return_item.quantity
                            inventory.quantity -= return_item.quantity
                            inventory.save()
                            
                            # Log inventory adjustment
                            Activity.objects.create(
                                actor_employee=employee,
                                verb="Adjusted",
                                description=f"Reduced inventory for {return_item.inspection_item.po_item.item.name} by {return_item.quantity} due to return slip approval"
                            )
                    except Inventory.DoesNotExist:
                        logger.warning(f"Inventory not found for item {return_item.inspection_item.po_item.item.name}")
                
                # Send email to supplier (you'll need to implement this)
                # send_return_slip_email(return_slip)
                
                messages.success(request, f"Return slip {return_slip.return_slip_number} approved! Inventory adjusted for returned items.")
                
            elif action == "reject_return_slip":
                return_slip.status = 'rejected'
                return_slip.approved_by = employee
                return_slip.approved_date = timezone.now()
                return_slip.save()
                
                # Update receiving inspection status back to submitted
                return_slip.inspection.status = 'submitted'
                return_slip.inspection.save()
                
                messages.success(request, f"Return slip {return_slip.return_slip_number} rejected.")
            
            return redirect("superadmin_dashboard")

        # -------------------
        # EMPLOYEE CREATION
        # -------------------
        if "username" in request.POST:
            username = request.POST.get("username", "").strip()
            password = request.POST.get("password", "").strip()
            first_name = request.POST.get("first_name", "").strip()
            last_name = request.POST.get("last_name", "").strip()
            email = request.POST.get("email", "").strip()
            role_post = request.POST.get("role", "").strip()
            branch_id = request.POST.get("branch")
            department_post = request.POST.get("department", "").strip()

            if not (username and password and first_name and last_name and email and role_post and branch_id and department_post):
                messages.error(request, "Please fill all required fields.")
                return redirect("superadmin_dashboard")

            if Employee.objects.filter(username=username).exists() or Employee.objects.filter(email=email).exists():
                messages.error(request, "Username or email already exists.")
                return redirect("superadmin_dashboard")

            branch = Branch.objects.filter(branch_id=branch_id).first()
            if not branch:
                messages.error(request, "Invalid branch selected.")
                return redirect("superadmin_dashboard")

            new_employee = Employee(
                username=username,
                first_name=first_name,
                last_name=last_name,
                email=email,
                role=role_post,
                branch=branch,
                department=department_post
            )
            new_employee.set_password(password)
            try:
                new_employee.full_clean()
                new_employee.save()
            except Exception as e:
                messages.error(request, f"Failed to create employee: {str(e)}")
                return redirect("superadmin_dashboard")

            try:
                Activity.objects.create(
                    actor_employee=employee if employee else None,
                    verb="Created",
                    description=f"Created employee {first_name} {last_name}"
                )
            except Exception:
                pass

            messages.success(request, f"Employee {first_name} {last_name} created successfully!")
            return redirect("superadmin_dashboard")

    # DASHBOARD DATA
    pending_approvals = build_pending_approvals()
    branches = Branch.objects.all()
    employees = Employee.objects.select_related("branch").all()
    total_employees = employees.count()
    total_branches = branches.count()
    total_reports = 0
    logs = Activity.objects.select_related("actor_employee").order_by('-created_at')[:50]


    role_counts = {
        'SuperAdmin': employees.filter(role='SuperAdmin').count(),
        'Admin': employees.filter(role='Admin').count(),
        'Manager': employees.filter(role='Manager').count(),
        'Staff': employees.filter(role='Staff').count(),
    }

    role_percent = {k: int(round((v / total_employees) * 100)) if total_employees else 0 for k, v in role_counts.items()}
    suppliers = Supplier.objects.all().order_by('-created_at')

    return render(request, "main/superadmin.html", {
        "employee": employee,
        "branch_name": branch_name,
        "role": role,
        "total_employees": total_employees,
        "total_branches": total_branches,
        "total_reports": total_reports,
        "role_counts": role_counts,
        "role_percent": role_percent,
        "branches": branches,
        "employees": employees,
        "suppliers": suppliers,
        "pending_approvals": pending_approvals,
        "department_choices": DEPARTMENT_CHOICES,
        "logs": logs,
    })

def admin_dashboard(request):
    employee_id = request.session.get('employee_id')
    if not employee_id:
        return redirect('login')
    
    try:
        employee = Employee.objects.get(employee_id=employee_id)
        
        # Get branch inventory
        inventory = Inventory.objects.filter(branch=employee.branch).select_related('item')
        
        context = {
            'employee': employee,
            'inventory': inventory,
            'branch_name': employee.branch.name,
        }
        
        return render(request, 'main/admin.html', context)
        
    except Employee.DoesNotExist:
        messages.error(request, 'Employee not found.')
        return redirect('login')


def manager_dashboard(request):
    employee_id = request.session.get('employee_id')
    if not employee_id:
        return redirect('login')
    
    try:
        employee = Employee.objects.get(employee_id=employee_id)
        
        # Get requisitions for manager's branch that are not deleted
        all_requisitions = Requisition.objects.filter(
            branch=employee.branch, 
            is_deleted=False
        ).select_related('requested_by', 'branch', 'edited_by_manager').prefetch_related('items__item')
        
        # Calculate stats
        pending_reviews = all_requisitions.filter(status='Pending')
        approved_reviews = all_requisitions.filter(status='Approved')
        processing_reviews = all_requisitions.filter(status='Processing')
        denied_reviews = all_requisitions.filter(status='Rejected')
        edited_reviews = all_requisitions.filter(status='Edited')
        
        # Enhanced logs query - explicitly include all non-pending and edited requisitions
        requisition_logs = Requisition.objects.filter(
            branch=employee.branch
        ).filter(
            models.Q(is_deleted=True) | 
            models.Q(status__in=['Approved', 'Rejected', 'Processing', 'Edited']) |
            models.Q(edited_by_manager__isnull=False)
        ).select_related(
            'requested_by', 'approved_by', 'deleted_by', 'edited_by_manager'
        ).order_by(
            '-created_at'
        )
        
        context = {
            'employee': employee,
            'all_requisitions': all_requisitions,
            'pending_reviews': pending_reviews,
            'approved_reviews': approved_reviews,
            'processing_reviews': processing_reviews,
            'denied_reviews': denied_reviews,
            'edited_reviews': edited_reviews,
            'requisition_logs': requisition_logs,
            'pending_requests': pending_reviews.count(),
            'approved_this_month': approved_reviews.filter(
                approved_at__month=timezone.now().month,
                approved_at__year=timezone.now().year
            ).count(),
        }
        
        return render(request, 'main/manager.html', context)
        
    except Employee.DoesNotExist:
        messages.error(request, 'Employee not found.')
        return redirect('login')

def staff_dashboard(request):
    # Small refactor: reuse helper for employee lookup
    employee, branch_name = get_employee_from_session(request)

    # Get document data - FIXED: use uploaded_at instead of created_at
    from ..models import Document
    documents = Document.objects.all().order_by('-uploaded_at')[:50]  # Use uploaded_at instead of created_at
    pending_documents = Document.objects.filter(doc_status="For Review")
    
    # Document category choices
    category_choices = Document.DOC_CATEGORY_CHOICES
    
    # Access choices for upload form
    from ..models import TempAccess
    access_choices = TempAccess.objects.all()

    if employee:
        try:
            branch = employee.branch
            branch_name = employee.branch.name
            print(f"DEBUG: Employee found: {employee.first_name} {employee.last_name}")
            print(f"DEBUG: Branch: {employee.branch.name} (ID: {employee.branch.branch_id})")
            
            # Get items
            items = Item.objects.filter(
                models.Q(status='Approved') | models.Q(is_active=True)
            ).distinct()
            print(f"DEBUG: Found {items.count()} items")
            
            categories = Category.objects.all()
            suppliers = Supplier.objects.filter(is_active=True)

            # ============================================
            # UPDATED: Get supplier items for requisition form
            # USING EXACT SAME LOGIC AS INVENTORY_DASHBOARD
            # ============================================
            supplier_items_data = []
            
            print(f"DEBUG: Getting items for branch: {branch.name} (ID: {branch.branch_id})")
            
            # DIRECT SQL QUERY APPROACH (EXACT SAME AS INVENTORY_DASHBOARD)
            from django.db import connection
            
            try:
                with connection.cursor() as cursor:
                    sql = """
                        SELECT 
                            s.supplier_id,
                            s.name AS supplier_name,
                            i.item_id,
                            i.name AS item_name,
                            i.unit,
                            i.unit_cost AS item_unit_cost,
                            c.name AS category_name,
                            si.unit_cost AS supplier_unit_cost,
                            si.lead_time_days,
                            inv.stock_on_hand AS inventory_quantity,
                            b.branch_id,
                            b.name AS branch_name
                        FROM main_supplier AS s
                        JOIN main_supplieritem AS si 
                            ON s.supplier_id = si.supplier_id
                        JOIN main_item AS i 
                            ON si.item_id = i.item_id
                        LEFT JOIN main_category AS c 
                            ON i.category_id = c.category_id
                        JOIN main_inventory AS inv 
                            ON inv.item_id = i.item_id
                        JOIN main_branch AS b 
                            ON inv.branch_id = b.branch_id
                        WHERE b.branch_id = %s 
                            AND si.is_active = TRUE 
                            AND s.is_active = TRUE
                            AND i.status = 'Approved'
                        ORDER BY s.name, i.name
                    """
                    
                    cursor.execute(sql, [branch.branch_id])
                    rows = cursor.fetchall()
                    
                    print(f"DEBUG: SQL query returned {len(rows)} rows for staff dashboard")
                    
                    # Process each row
                    for row in rows:
                        (
                            supplier_id, supplier_name, item_id, item_name, item_unit,
                            item_unit_cost, category_name, supplier_unit_cost, lead_time_days,
                            inventory_quantity, branch_id, branch_name
                        ) = row
                        
                        # Use supplier unit cost if available, otherwise use item unit cost
                        unit_cost = float(supplier_unit_cost or item_unit_cost or 0)
                        
                        supplier_items_data.append({
                            'supplier_id': str(supplier_id),
                            'item_id': str(item_id),
                            'item__name': item_name,
                            'item__unit': item_unit,
                            'item__unit_cost': str(unit_cost),
                            'item__category__name': category_name or 'Uncategorized',
                            'supplier__name': supplier_name,
                            'stock_on_hand': inventory_quantity,
                            'stock_display': str(inventory_quantity),
                            'has_inventory': inventory_quantity > 0,
                            'has_supplier': True
                        })
                        
            except Exception as e:
                print(f"ERROR in SQL query (staff_dashboard): {e}")
                # Fallback to Django ORM if SQL fails
                print("Falling back to Django ORM query...")
                
                # ORM equivalent of your SQL
                supplier_items = SupplierItem.objects.filter(
                    is_active=True,
                    supplier__is_active=True,
                    item__inventories__branch=branch,
                    item__status="Approved"
                ).select_related(
                    'supplier', 'item', 'item__category'
                ).prefetch_related(
                    'item__inventories'
                ).distinct().order_by('supplier__name', 'item__name')
                
                print(f"DEBUG: ORM query returned {supplier_items.count()} items")
                
                for si in supplier_items:
                    # Get inventory for this specific branch
                    inventory = Inventory.objects.filter(
                        item=si.item,
                        branch=branch
                    ).first()
                    
                    stock_on_hand = inventory.stock_on_hand if inventory else 0
                    
                    # Use supplier unit cost if available, otherwise use item unit cost
                    unit_cost = float(si.unit_cost or si.item.unit_cost or 0)
                    
                    supplier_items_data.append({
                        'supplier_id': str(si.supplier_id),
                        'item_id': str(si.item_id),
                        'item__name': si.item.name,
                        'item__unit': si.item.unit,
                        'item__unit_cost': str(unit_cost),
                        'item__category__name': si.item.category.name if si.item.category else 'Uncategorized',
                        'supplier__name': si.supplier.name,
                        'stock_on_hand': stock_on_hand,
                        'stock_display': str(stock_on_hand),
                        'has_inventory': stock_on_hand > 0,
                        'has_supplier': True
                    })
            
            # Debug output
            print(f"\nDEBUG: Staff dashboard created {len(supplier_items_data)} supplier items entries")
            print(f"DEBUG: Sample of first 5 items:")
            for i, item_data in enumerate(supplier_items_data[:5]):
                print(f"  {i+1}. {item_data['item__name']} - Stock: {item_data['stock_on_hand']} - Supplier: {item_data['supplier__name']}")

            total_requests = Requisition.objects.filter(requested_by=employee).count()
            pending_requests = Requisition.objects.filter(requested_by=employee, status='Pending').count()
            approved_requests = Requisition.objects.filter(requested_by=employee, status='Approved').count()
            requisitions = Requisition.objects.filter(requested_by=employee).order_by('-created_at')[:5]
            inventory = Inventory.objects.filter(branch=employee.branch).select_related('item')[:10]
            my_requisitions = Requisition.objects.filter(requested_by=employee).order_by('-created_at')

        except Employee.DoesNotExist:
            print("DEBUG: Employee does not exist")
            # fallback defaults
            items = Item.objects.none()
            categories = Category.objects.none()
            suppliers = Supplier.objects.none()
            supplier_items_data = []
            total_requests = pending_requests = approved_requests = 0
            requisitions = inventory = my_requisitions = []
            employee = None
    else:
        print("DEBUG: No employee found in session")
        # defaults
        items = Item.objects.none()
        categories = Category.objects.none()
        suppliers = Supplier.objects.none()
        supplier_items_data = []
        total_requests = pending_requests = approved_requests = 0
        requisitions = inventory = my_requisitions = []
        employee = None

    return render(request, "main/staff.html", {
        "branch_name": branch_name,
        "employee_id": request.session.get("employee_id"),
        "role": employee.role if employee else "Unknown",
        "employee": employee,
        "items": items,
        "categories": categories,
        "suppliers": suppliers,
        "supplier_items": supplier_items_data,
        "total_requests": total_requests,
        "pending_requests": pending_requests,
        "approved_requests": approved_requests,
        "requisitions": requisitions,
        "inventory": inventory,
        "my_requisitions": my_requisitions,
        "branch_id": employee.branch.branch_id if employee else None,
        # Document tracking data
        "documents": documents,
        "pending_documents": pending_documents,
        "category_choices": category_choices,
        "access_choices": access_choices,
    })

def inventory_dashboard(request):
    employee_id = request.session.get("employee_id")
    branch = None
    employee = None
    branch_name = "Unknown"

    if employee_id:
        try:
            employee = Employee.objects.get(employee_id=employee_id)
            branch = employee.branch
            branch_name = branch.name
            print(f"DEBUG: Employee branch: {branch.name} (ID: {branch.branch_id})")
        except Employee.DoesNotExist:
            employee_id = "Unknown"

    categories = Category.objects.all()
    suppliers = Supplier.objects.filter(is_active=True)

    # Stats - UPDATED to include incoming deliveries AND receiving inspection counts
    # Get items that have inventory in this branch AND are approved
    total_items = Item.objects.filter(
        status="Approved",
        inventories__branch=branch  # Filter by branch through inventory relationship
    ).distinct().count()

    low_stock = Inventory.objects.filter(
        branch=branch,  # Add branch filter
        stock_on_hand__lte=10,
        item__status="Approved"
    ).count()
    
    pending_deliveries = PurchaseOrder.objects.filter(
        branch=branch,
        status='supplier_confirmed'
    ).count()

    incoming_pos = PurchaseOrder.objects.filter(
        branch=branch,
        status='supplier_confirmed'
    ).select_related('supplier', 'created_by').order_by('-approved_at')
    
    delivered_pos = PurchaseOrder.objects.filter(
        branch=branch,
        status='delivered_for_inspection'
    ).select_related('supplier').prefetch_related('delivery_receipts').order_by('-delivery_receipts__delivery_date')[:10]

    receiving_inspection_pos = PurchaseOrder.objects.filter(
        branch=branch,
        status='delivered_for_inspection'
    ).select_related('supplier').prefetch_related(
        'delivery_receipts',
        'items__item'
    ).order_by('-delivery_receipts__delivery_date')
    
    awaiting_approval_pos = PurchaseOrder.objects.filter(
        branch=branch,
        status='awaiting_receiving_approval'
    ).select_related('supplier').prefetch_related(
        'receiving_inspections',
        'receiving_inspections__inspected_by'
    ).order_by('-receiving_inspections__inspected_date')

    # -----------------------
    # Stock Forecasting Logic
    # -----------------------
    forecast_results = []
    
    if branch:  # Only calculate if employee has a branch
        # Get all inventories for this branch
        inventories = Inventory.objects.filter(
            branch=branch,
            item__status="Approved"
        ).select_related("item", "branch")

        forecast_days = 30
        today = timezone.now()

        for inv in inventories:
            item = inv.item
            branch_obj = inv.branch

            # Past 60 days usage from approved requisitions
            start_date = today - timedelta(days=60)
            
            # Get requisitions for this item
            requisitions = RequisitionItem.objects.filter(
                requisition__branch=branch_obj,
                requisition__created_at__gte=start_date,
                item=item,
                quantity_approved__isnull=False
            ).select_related('requisition')

            if requisitions.exists():
                try:
                    # Prepare data for forecasting
                    data = []
                    for r in requisitions:
                        if r.quantity_approved and r.quantity_approved > 0:
                            data.append({
                                'date': r.requisition.created_at.date(),
                                'quantity': r.quantity_approved
                            })
                    
                    if data:
                        df = pd.DataFrame(data)
                        df = df.groupby('date').sum().reset_index()
                        df['date_ordinal'] = df['date'].apply(lambda x: x.toordinal())

                        X = df[['date_ordinal']]
                        y = df['quantity']

                        # Train linear regression model
                        model = LinearRegression()
                        model.fit(X, y)

                        # Forecast for next 30 days
                        future_dates = [today + timedelta(days=i) for i in range(1, forecast_days + 1)]
                        future_ordinals = np.array([d.toordinal() for d in future_dates]).reshape(-1, 1)
                        forecasted_usage = model.predict(future_ordinals)
                        total_forecasted = max(0, forecasted_usage.sum())
                        avg_daily_forecast = total_forecasted / forecast_days if forecast_days > 0 else 0
                        
                        # Calculate days left of stock
                        if avg_daily_forecast > 0:
                            days_left = inv.stock_on_hand / avg_daily_forecast
                        else:
                            days_left = float('inf')  # No usage forecasted
                    else:
                        total_forecasted = 0
                        avg_daily_forecast = 0
                        days_left = float('inf')
                        
                except Exception as e:
                    print(f"Error in forecasting for item {item.name}: {e}")
                    total_forecasted = 0
                    avg_daily_forecast = 0
                    days_left = float('inf')
            else:
                total_forecasted = 0
                avg_daily_forecast = 0
                days_left = float('inf')

            # Determine status based on days left
            if days_left < 7:
                status = "critical"
                status_text = "Critical"
            elif days_left < 14:
                status = "warning"
                status_text = "Low"
            elif days_left < 30:
                status = "normal"
                status_text = "Normal"
            elif days_left == float('inf'):
                status = "no-usage"
                status_text = "No Usage"
            else:
                status = "good"
                status_text = "Good"

            forecast_results.append({
                'inventory_id': inv.inventory_id,
                'branch': branch_obj.name,
                'item': item.name,
                'item_description': item.description,
                'unit': item.unit,
                'stock_on_hand': inv.stock_on_hand,
                'unit_cost': item.unit_cost,
                'forecasted_30d_usage': round(total_forecasted, 1),
                'avg_daily_usage': round(avg_daily_forecast, 2),
                'days_left': round(days_left, 1) if days_left != float('inf') else "∞",
                'status': status,
                'status_text': status_text,
                'has_forecast_data': requisitions.exists() and len(data) > 0 if 'data' in locals() else False
            })

    # ============================================
    # UPDATED: Get supplier items for requisition form
    # Using the exact SQL logic you provided
    # ============================================
    supplier_items_data = []
    supplier_items_json = "[]"  # Default empty JSON

    if branch:
        print(f"DEBUG: Getting items for branch: {branch.name} (ID: {branch.branch_id})")
        
        # DIRECT SQL QUERY APPROACH (Most accurate - matches your SQL exactly)
        # This gets all items that have inventory in this branch AND have active suppliers
        from django.db import connection
        
        try:
            with connection.cursor() as cursor:
                sql = """
                    SELECT 
                        s.supplier_id,
                        s.name AS supplier_name,
                        i.item_id,
                        i.name AS item_name,
                        i.unit,
                        i.unit_cost AS item_unit_cost,
                        c.name AS category_name,
                        si.unit_cost AS supplier_unit_cost,
                        si.lead_time_days,
                        inv.stock_on_hand AS inventory_quantity,
                        b.branch_id,
                        b.name AS branch_name
                    FROM main_supplier AS s
                    JOIN main_supplieritem AS si 
                        ON s.supplier_id = si.supplier_id
                    JOIN main_item AS i 
                        ON si.item_id = i.item_id
                    LEFT JOIN main_category AS c 
                        ON i.category_id = c.category_id
                    JOIN main_inventory AS inv 
                        ON inv.item_id = i.item_id
                    JOIN main_branch AS b 
                        ON inv.branch_id = b.branch_id
                    WHERE b.branch_id = %s 
                        AND si.is_active = TRUE 
                        AND s.is_active = TRUE
                        AND i.status = 'Approved'
                    ORDER BY s.name, i.name
                """
                
                cursor.execute(sql, [branch.branch_id])
                rows = cursor.fetchall()
                
                print(f"DEBUG: SQL query returned {len(rows)} rows")
                
                # Process each row
                for row in rows:
                    (
                        supplier_id, supplier_name, item_id, item_name, item_unit,
                        item_unit_cost, category_name, supplier_unit_cost, lead_time_days,
                        inventory_quantity, branch_id, branch_name
                    ) = row
                    
                    # Use supplier unit cost if available, otherwise use item unit cost
                    unit_cost = float(supplier_unit_cost or item_unit_cost or 0)
                    
                    supplier_items_data.append({
                        'supplier_id': str(supplier_id),
                        'item_id': str(item_id),
                        'item__name': item_name,
                        'item__unit': item_unit,
                        'item__unit_cost': str(unit_cost),
                        'item__category__name': category_name or 'Uncategorized',
                        'supplier__name': supplier_name,
                        'stock_on_hand': inventory_quantity,
                        'stock_display': str(inventory_quantity),
                        'has_inventory': inventory_quantity > 0,
                        'has_supplier': True
                    })
                    
        except Exception as e:
            print(f"ERROR in SQL query: {e}")
            # Fallback to Django ORM if SQL fails
            print("Falling back to Django ORM query...")
            
            # ORM equivalent of your SQL
            supplier_items = SupplierItem.objects.filter(
                is_active=True,
                supplier__is_active=True,
                item__inventories__branch=branch,
                item__status="Approved"
            ).select_related(
                'supplier', 'item', 'item__category'
            ).prefetch_related(
                'item__inventories'
            ).distinct().order_by('supplier__name', 'item__name')
            
            print(f"DEBUG: ORM query returned {supplier_items.count()} items")
            
            for si in supplier_items:
                # Get inventory for this specific branch
                inventory = Inventory.objects.filter(
                    item=si.item,
                    branch=branch
                ).first()
                
                stock_on_hand = inventory.stock_on_hand if inventory else 0
                
                # Use supplier unit cost if available, otherwise use item unit cost
                unit_cost = float(si.unit_cost or si.item.unit_cost or 0)
                
                supplier_items_data.append({
                    'supplier_id': str(si.supplier_id),
                    'item_id': str(si.item_id),
                    'item__name': si.item.name,
                    'item__unit': si.item.unit,
                    'item__unit_cost': str(unit_cost),
                    'item__category__name': si.item.category.name if si.item.category else 'Uncategorized',
                    'supplier__name': si.supplier.name,
                    'stock_on_hand': stock_on_hand,
                    'stock_display': str(stock_on_hand),
                    'has_inventory': stock_on_hand > 0,
                    'has_supplier': True
                })
        
        # Debug output
        print(f"\nDEBUG: Created {len(supplier_items_data)} supplier items entries")
        print(f"DEBUG: First 5 items:")
        for i, item_data in enumerate(supplier_items_data[:5]):
            print(f"  {i+1}. {item_data['item__name']} - Supplier: {item_data['supplier__name']} - Stock: {item_data['stock_on_hand']}")
        
        # Convert to JSON string for template
        import json
        from django.core.serializers.json import DjangoJSONEncoder
        supplier_items_json = json.dumps(supplier_items_data, cls=DjangoJSONEncoder)

    # Handle POST for new item creation
    if request.method == "POST":
        item_name = request.POST.get("item_name")
        quantity_on_hand = request.POST.get("quantity")
        unit_of_measure = request.POST.get("unit_of_measure")
        unit_cost = request.POST.get("unit_cost")
        description = request.POST.get("description")
        category_id = request.POST.get("category")
        supplier_ids = request.POST.getlist("suppliers")

        try:
            category = Category.objects.get(pk=category_id)

            item = Item.objects.create(
                name=item_name,
                description=description,
                unit=unit_of_measure,
                unit_cost=unit_cost,
                category=category,
                status='Pending',
                is_active=False,
                created_by=employee,
                branch=branch,
            )

            Inventory.objects.create(
                item=item,
                branch=branch,
                quantity=int(quantity_on_hand),
                stock_on_hand=int(quantity_on_hand)
            )

            for sid in supplier_ids:
                supplier = Supplier.objects.get(pk=sid)
                SupplierItem.objects.create(
                    supplier=supplier,
                    item=item,
                    unit_cost=unit_cost,
                    lead_time_days=0,
                    is_active=True
                )

            messages.success(request, "Item submitted for approval.")
            return redirect("inventory_dashboard")

        except Exception as e:
            messages.error(request, f"Error: {str(e)}")

    # GET INVENTORY DATA for stock management section
    inventories = (
        Inventory.objects.filter(
            branch=branch,
            item__status="Approved"
        )
        .select_related("item", "branch")
        .order_by("item__name")
    )

    search_name = request.GET.get("search_name")
    search_unit = request.GET.get("search_unit")
    search_id = request.GET.get("search_id")

    if search_name:
        inventories = inventories.filter(item__name__icontains=search_name)
    if search_unit:
        inventories = inventories.filter(item__unit__icontains=search_unit)
    if search_id:
        inventories = inventories.filter(item__item_id=search_id)

    return render(request, "main/inventory.html", {
        "branch_name": branch_name,
        "employee_id": employee_id,
        "categories": categories,
        "suppliers": suppliers,
        "inventories": inventories,
        "employee": employee,
        "forecast_results": forecast_results,
        "forecast_days": 30,  # For display in template

        # UPDATED: Supplier items for requisition form - Using SQL logic
        "supplier_items": supplier_items_data,
        "supplier_items_json": supplier_items_json,

        # Stats
        "total_items": total_items,
        "low_stock": low_stock,
        "pending_deliveries": pending_deliveries,
        
        # Incoming deliveries data
        "incoming_pos": incoming_pos,
        "delivered_pos": delivered_pos,
        
        # Receiving inspection data
        "receiving_inspection_pos": receiving_inspection_pos,
        "awaiting_approval_pos": awaiting_approval_pos,
        "today": timezone.now(),
    })

def purchase_order_dashboard(request):
    employee_id = request.session.get("employee_id")
    if not employee_id:
        return redirect('login')

    try:
        employee = Employee.objects.get(employee_id=employee_id)
        branch = employee.branch

        # ============================================
        # DEBUGGING: Check all requisitions first
        # ============================================
        print(f"\n{'='*60}")
        print("[DEBUG] PURCHASE ORDER DASHBOARD - DEBUG INFO")
        print(f"{'='*60}")
        
        # Get ALL requisitions in the branch
        all_requisitions = Requisition.objects.filter(branch=branch)
        print(f"\n[DEBUG] ALL Requisitions in branch: {all_requisitions.count()}")
        
        for req in all_requisitions:
            # Check if purchase_orders field exists (ManyToMany relationship)
            po_count = req.purchase_orders.count() if hasattr(req, 'purchase_orders') else 0
            print(f"  - Req #{req.requisition_id}: Status='{req.status}', POs={po_count}, Created={req.created_at}")
        
        # ============================================
        # APPROVED REQUISITIONS FILTERING
        # ============================================
        
        # Check if purchase_orders field exists on Requisition model
        if hasattr(Requisition, 'purchase_orders'):
            # Use ManyToMany relationship
            approved_requisitions = Requisition.objects.filter(
                status='Approved', 
                branch=branch,
                purchase_orders__isnull=True
            ).distinct().order_by('-created_at')
            print(f"\n[DEBUG] Using ManyToMany 'purchase_orders' field for filtering")
        else:
            # Alternative: Check via PurchaseOrder reverse relationship
            print(f"\n[DEBUG] 'purchase_orders' field not found. Using alternative filtering")
            
            # Get all approved requisitions
            all_approved = Requisition.objects.filter(
                status='Approved', 
                branch=branch
            )
            
            # Manually filter requisitions that don't have linked POs
            approved_requisitions = []
            for req in all_approved:
                # Check if any PO has this requisition linked
                po_exists = PurchaseOrder.objects.filter(requisitions=req).exists()
                if not po_exists:
                    approved_requisitions.append(req)
            
            print(f"[DEBUG] Manually filtered {len(approved_requisitions)} requisitions without POs")
        
        print(f"\n[DEBUG] Available requisitions without POs: {approved_requisitions.count()}")
        for req in approved_requisitions:
            po_count = req.purchase_orders.count() if hasattr(req, 'purchase_orders') else 0
            print(f"  - Available: Req #{req.requisition_id} (POs={po_count}): {req.remarks}")
        
        # ============================================
        # For debugging: If still empty, try alternative queries
        # ============================================
        if len(approved_requisitions) == 0:
            print(f"\n[DEBUG] No requisitions found with current query. Trying alternatives...")
            
            # Alternative 1: Check all approved requisitions
            all_approved = Requisition.objects.filter(status='Approved', branch=branch)
            print(f"  All approved requisitions: {all_approved.count()}")
            for req in all_approved:
                po_count = req.purchase_orders.count() if hasattr(req, 'purchase_orders') else 0
                print(f"    - Req #{req.requisition_id}: Status='{req.status}', POs={po_count}")
            
            # Alternative 2: Check different statuses
            print(f"\n  Checking other possible statuses:")
            for status in ['Processing', 'Pending', 'Fulfilled', 'Rejected']:
                count = Requisition.objects.filter(status=status, branch=branch).count()
                if count > 0:
                    print(f"    - {status}: {count} requisitions")
        
        print(f"\n{'='*60}\n")
        
        # ============================================
        # REST OF YOUR ORIGINAL CODE
        # ============================================
        
        # UPDATED: Active orders now include supplier_confirmed status
        active_orders = PurchaseOrder.objects.filter(
            branch=branch, 
            status__in=['Pending', 'Ordered', 'supplier_confirmed']
        ).count()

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

        # ENHANCED: Get ALL POs for the branch with related data AND include log data
        po_logs = PurchaseOrder.objects.filter(branch=branch)\
            .select_related('supplier', 'created_by', 'approved_by')\
            .prefetch_related('logs', 'logs__action_by')\
            .order_by('-created_at')

        # Original debug prints
        print(f"DEBUG - PO Logs count: {po_logs.count()}")
        print(f"DEBUG - Purchase Orders count: {purchase_orders.count()}")
        print(f"DEBUG - Branch: {branch.name}")
        
        # Print log details for debugging
        for po in po_logs:
            print(f"PO #{po.po_id} - Status: {po.status} - Logs: {po.logs.count()}")
            for log in po.logs.all():
                print(f"  - Log: {log.action} by {log.action_by} at {log.created_at}")

        # Suppliers (for create PO form)
        suppliers = Supplier.objects.filter(is_active=True)

        # UPDATED: Supplier Responses Data
        sent_to_supplier_pos = PurchaseOrder.objects.filter(
            branch=branch, 
            status__in=['sent_to_supplier', 'supplier_confirmed', 'supplier_declined']
        ).select_related('supplier').prefetch_related('requisitions').order_by('-approved_at')
        
        # UPDATED: Response statistics using new statuses
        sent_to_supplier_count = sent_to_supplier_pos.filter(status='sent_to_supplier').count()
        accepted_count = sent_to_supplier_pos.filter(status='supplier_confirmed').count()
        rejected_count = sent_to_supplier_pos.filter(status='supplier_declined').count()
        pending_response_count = sent_to_supplier_pos.filter(
            status='sent_to_supplier', 
            supplier_response='pending'
        ).count()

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
            'po_logs': po_logs,
            
            # UPDATED: Supplier Responses data with new statuses
            'sent_to_supplier_pos': sent_to_supplier_pos,
            'sent_to_supplier_count': sent_to_supplier_count,
            'accepted_count': accepted_count,
            'rejected_count': rejected_count,
            'pending_response_count': pending_response_count,
            
            # Debug info for template (optional)
            'debug_mode': True,
            'total_requisitions': all_requisitions.count(),
        }

        return render(request, 'main/PO.html', context)

    except Employee.DoesNotExist:
        return redirect('login')
#-------------------------------MOVE TO INVENTORY OFFICER DASHBOARD LATER----------------------------#
def override_stock(request):
    employee_id = request.session.get("employee_id")
    employee = Employee.objects.get(employee_id=employee_id) if employee_id else None

    if request.method == "POST":
        inventory_id = request.POST.get("inventory_id")
        new_quantity = request.POST.get("new_quantity")

        inventory = get_object_or_404(Inventory, inventory_id=inventory_id)

        # Instead of saving directly, create a pending request
        StockOverrideRequest.objects.create(
            inventory=inventory,
            requested_by=employee,
            new_quantity=int(new_quantity),
            status='Pending'
        )

        messages.success(request, f"Stock override request for {inventory.item.name} submitted for approval.")
        return redirect('inventory_dashboard')

#-------------------------------SUPERADMIN DASHBOARD LATER----------------------------#
def manage_users(request):
    branches = Branch.objects.all()
    employees = Employee.objects.select_related("branch").all()

    actor_employee = None
    employee_id = request.session.get("employee_id")
    if employee_id:
        actor_employee = Employee.objects.filter(employee_id=employee_id).first()

    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        first_name = request.POST.get("first_name")
        last_name = request.POST.get("last_name")
        email = request.POST.get("email")
        role = request.POST.get("role")
        branch_id = request.POST.get("branch")

        if not (username and password and first_name and last_name and email and role and branch_id):
            messages.error(request, "Please fill all required fields and select a branch.")
            return redirect("manage_users")

        if Employee.objects.filter(email=email).exists():
            messages.error(request, "An Employee with this email already exists.")
            return redirect("manage_users")
        
        # robust branch lookup
        try:
            branch_lookup = int(branch_id)
        except (TypeError, ValueError):
            branch_lookup = None
   
        branch = None
        if branch_lookup is not None:
            branch = Branch.objects.filter(branch_id=branch_lookup).first()
        if not branch:
            messages.error(request, "Invalid branch selected.")
            return redirect("manage_users")

        new_employee = Employee(
            username=username,
            first_name=first_name,
            last_name=last_name,
            email=email,
            role=role,
            branch=branch
        )
        new_employee.set_password(password)

        try:
            new_employee.full_clean()
            new_employee.save()

            # record activity
            try:
                Activity.objects.create(
                    actor_employee=actor_employee,
                    verb="Created",
                    description=f"Created employee {new_employee.first_name} {new_employee.last_name}"
                )
            except Exception:
                logger.exception("Failed to log activity for created employee")

            messages.success(request, f"Employee {first_name} {last_name} created successfully!")
        except IntegrityError:
            logger.exception("Integrity error when creating employee in manage_users")
            messages.error(request, "Failed to create employee (duplicate or DB error).")
        except Exception as e:
            logger.exception("Error when creating employee in manage_users")
            messages.error(request, f"Failed to create employee: {str(e)}")

        return redirect("manage_users")

    return render(request, "main/manage_users.html", {
        "employees": employees,
        "branches": branches,
    })