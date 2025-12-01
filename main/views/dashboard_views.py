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

from datetime import timedelta
import pandas as pd
from sklearn.linear_model import LinearRegression
import numpy as np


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
    c.drawString(50, height - 230, f"Remarks: {po.remarks or ''}")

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
            'supplier', 'branch', 'created_by', 'requisition'
        ).prefetch_related(
            'items__item',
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
            'requisition': {
                'requisition_id': po.requisition.requisition_id,
            } if po.requisition else None,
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


def build_pending_approvals():
    """
    Build a dictionary of pending items/overrides/requisitions/purchase_orders
    used by a few admin views.
    """
    pending_items = Item.objects.filter(status="Pending")
    pending_overrides = StockOverrideRequest.objects.filter(status='Pending') \
        .select_related('inventory', 'requested_by')

    pending_requisition = (
        Requisition.objects.filter(status="Pending", is_deleted=False)
        .select_related("requested_by", "branch", "approved_by", "deleted_by")
        .prefetch_related("items__item")
    )

    # ENHANCED: Include more related data for purchase orders
    pending_purchase_orders = PurchaseOrder.objects.filter(status='Pending') \
        .select_related('supplier', 'branch', 'created_by') \
        .prefetch_related('items__item', 'requisition')  # Added requisition and items
    
    # NEW: Receiving approvals (awaiting_receiving_approval status)
    pending_receiving_approvals = ReceivingInspection.objects.filter(
        status='submitted'
    ).select_related('purchase_order', 'purchase_order__supplier', 'purchase_order__branch', 'inspected_by') \
     .prefetch_related('items', 'items__po_item', 'items__po_item__item')
    
    # NEW: Return slip approvals
    pending_return_slip_approvals = ReturnSlip.objects.filter(
        status='pending'
    ).select_related('purchase_order', 'purchase_order__supplier', 'purchase_order__branch', 'created_by') \
     .prefetch_related('items', 'items__inspection_item', 'items__inspection_item__po_item__item')
    # Stock In: Pending and not deleted
    pending_stock_in = Requisition.objects.filter(
        status="Pending",
        requisition_type="IN",
        is_deleted=False
    ).select_related("requested_by", "branch", "approved_by", "deleted_by") \
     .prefetch_related("items__item")

    # Stock Out: Pending and not deleted
    pending_stock_out = Requisition.objects.filter(
        status="Pending",
        requisition_type="OUT",
        is_deleted=False
    ).select_related("requested_by", "branch", "approved_by", "deleted_by") \
     .prefetch_related("items__item")

    pending_purchase_orders = PurchaseOrder.objects.filter(status='Pending') \
        .select_related('supplier', 'branch', 'created_by')
    
    all_pending_requisitions = pending_stock_in | pending_stock_out

    return {
        "items": pending_items,
        "overrides": pending_overrides,
        "requisition": pending_requisition,
        "purchase_orders": pending_purchase_orders,
        "receiving_approvals": pending_receiving_approvals,  # NEW
        "return_slip_approvals": pending_return_slip_approvals,  # NEW
        "requisition": all_pending_requisitions,
        "stock_in_requisitions": pending_stock_in,
        "stock_out_requisitions": pending_stock_out,
        "purchase_orders": pending_purchase_orders,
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
        # REQUISITION APPROVAL
        # -------------------
        requisition_id = request.POST.get("requisition_id")
        if requisition_id:
            requisition = get_object_or_404(Requisition, requisition_id=requisition_id)

            if action == "approve":
                if requisition.requisition_type == "OUT":
                    # Stock Out: check inventory
                    can_approve = True
                    for item in requisition.items.all():
                        inventory = Inventory.objects.filter(branch=requisition.branch, item=item.item).first()
                        available = inventory.stock_on_hand if inventory else 0
                        if item.quantity_requested > available:
                            can_approve = False
                            messages.error(
                                request,
                                f"Cannot approve Requisition #{requisition_id}: "
                                f"{item.item.name} requested ({item.quantity_requested}) "
                                f"exceeds available stock ({available})."
                            )
                            break
                    if can_approve:
                        # Reduce stock and approve
                        for item in requisition.items.all():
                            inventory = Inventory.objects.get(branch=requisition.branch, item=item.item)
                            inventory.stock_on_hand -= item.quantity_requested
                            inventory.save()
                            item.quantity_approved = item.quantity_requested
                            item.save()
                        requisition.status = "Approved"
                        requisition.approved_by = employee
                        requisition.approved_at = timezone.now()
                        requisition.save()
                        messages.success(request, f"Stock Out Requisition #{requisition_id} approved and inventory updated!")
                else:
                    # Stock In or other types
                    requisition.status = "Approved"
                    requisition.approved_by = employee
                    requisition.approved_at = timezone.now()
                    requisition.save()
                    messages.success(request, f"Stock In Requisition #{requisition_id} approved successfully!")

            elif action == "reject":
                requisition.status = "Rejected"
                requisition.approved_by = employee
                requisition.approved_at = timezone.now()
                requisition.save()
                messages.success(request, f"Requisition #{requisition_id} rejected.")

            return redirect("superadmin_dashboard")

        # -------------------
        # PURCHASE ORDER APPROVAL (with PDF)
        # -------------------
        po_id = request.POST.get("po_id")
        if po_id:
            po = get_object_or_404(PurchaseOrder, pk=po_id)
            if action == "approve":
                # CHANGE: Set status to 'sent_to_supplier' instead of 'Approved'
                po.status = "sent_to_supplier"  # This is the key change
                po.status = "Approved"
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
                messages.success(request, f"Purchase Order #{po.po_id} approved and PDF generated!")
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
                # Update inventory and PO status
                inspection.status = 'approved'
                inspection.save()
                
                # Update inventory for each accepted item
                for inspection_item in inspection.items.all():
                    if inspection_item.accepted_quantity > 0:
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
                
                # Update PO status based on receipt
                po = inspection.purchase_order
                total_accepted = sum(item.accepted_quantity for item in inspection.items.all())
                total_ordered = sum(item.ordered_quantity for item in inspection.items.all())
                
                if total_accepted == total_ordered:
                    po.status = 'fully_received'
                    # Update requisition status if exists
                    if po.requisition:
                        po.requisition.status = 'Fulfilled'
                        po.requisition.save()
                elif total_accepted > 0:
                    po.status = 'partially_received'
                else:
                    po.status = 'awaiting_receiving_approval'
                
                po.save()
                
                messages.success(request, f"Receiving inspection approved! Inventory updated.")
                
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

    # -------------------
    # DASHBOARD DATA
    # -------------------
    pending_approvals = build_pending_approvals()

    # Split requisitions into Stock In and Stock Out
    pending_requisitions = pending_approvals.get("requisition", Requisition.objects.none())
    stock_in_requisitions = pending_approvals.get("stock_in_requisitions", Requisition.objects.none())
    stock_out_requisitions = pending_approvals.get("stock_out_requisitions", Requisition.objects.none())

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
        "stock_in_requisitions": stock_in_requisitions,
        "stock_out_requisitions": stock_out_requisitions,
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
            branch_name = employee.branch.name
            items = Item.objects.filter(models.Q(status='Approved') | models.Q(is_active=True)).distinct()
            categories = Category.objects.all()
            suppliers = Supplier.objects.filter(is_active=True)

            supplier_items = SupplierItem.objects.filter(
                is_active=True,
                supplier__is_active=True
            ).select_related('item', 'item__category').values(
                'supplier_id', 'item_id', 'item__name', 'item__unit', 'item__unit_cost', 'item__category__name'
            )

            total_requests = Requisition.objects.filter(requested_by=employee).count()
            pending_requests = Requisition.objects.filter(requested_by=employee, status='Pending').count()
            approved_requests = Requisition.objects.filter(requested_by=employee, status='Approved').count()
            requisitions = Requisition.objects.filter(requested_by=employee).order_by('-created_at')[:5]
            inventory = Inventory.objects.filter(branch=employee.branch).select_related('item')[:10]
            my_requisitions = Requisition.objects.filter(requested_by=employee).order_by('-created_at')

        except Employee.DoesNotExist:
            # fallback defaults
            items = Item.objects.none()
            categories = Category.objects.none()
            suppliers = Supplier.objects.none()
            supplier_items = []
            total_requests = pending_requests = approved_requests = 0
            requisitions = inventory = my_requisitions = []
            employee = None
    else:
        # defaults
        items = Item.objects.none()
        categories = Category.objects.none()
        suppliers = Supplier.objects.none()
        supplier_items = []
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
        "supplier_items": list(supplier_items),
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
        except Employee.DoesNotExist:
            employee_id = "Unknown"

    categories = Category.objects.all()
    suppliers = Supplier.objects.filter(is_active=True)

    # Stats - UPDATED to include incoming deliveries AND receiving inspection counts
    total_items = Item.objects.filter(status="Approved").count()

    total_items = Item.objects.filter(status="Approved").count()
    low_stock = Inventory.objects.filter(
        stock_on_hand__lte=10,
        item__status="Approved"
    ).count()
    
    # NEW: Count POs waiting for delivery (supplier_confirmed status)
    pending_deliveries = PurchaseOrder.objects.filter(
        branch=branch,
        status='supplier_confirmed'
    ).count()

    # NEW: Get data for incoming deliveries section
    incoming_pos = PurchaseOrder.objects.filter(
        branch=branch,
        status='supplier_confirmed'
    ).select_related('supplier', 'created_by').order_by('-approved_at')
    
    delivered_pos = PurchaseOrder.objects.filter(
        branch=branch,
        status='delivered_for_inspection'
    ).select_related('supplier').prefetch_related('delivery_receipts').order_by('-delivery_receipts__delivery_date')[:10]

    # NEW: Get data for receiving inspection section
    receiving_inspection_pos = PurchaseOrder.objects.filter(
        branch=branch,
        status='delivered_for_inspection'
    ).select_related('supplier').prefetch_related(
        'delivery_receipts',
        'items__item'
    ).order_by('-delivery_receipts__delivery_date')
    
    # NEW: Get POs awaiting receiving approval
    awaiting_approval_pos = PurchaseOrder.objects.filter(
        branch=branch,
        status='awaiting_receiving_approval'
    ).select_related('supplier').prefetch_related(
        'receiving_inspections',
        'receiving_inspections__inspected_by'
    ).order_by('-receiving_inspections__inspected_date')

    # Handle POST for new item creation
    pending_deliveries = 0

    # Handle POST for adding item (your existing code)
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
                is_active=False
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

    # GET INVENTORY DATA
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

    # -----------------------
    # Stock Forecasting Logic
    # -----------------------
    forecast_days = 30
    today = timezone.now()
    forecast_results = []

    for inv in inventories:
        item = inv.item
        branch_obj = inv.branch

        # Past 60 days usage
        start_date = today - timedelta(days=60)
        requisitions = RequisitionItem.objects.filter(
            requisition__branch=branch_obj,
            requisition__created_at__gte=start_date,
            item=item,
            quantity_approved__isnull=False
        )

        if requisitions.exists():
            data = [{'date': r.requisition.created_at.date(), 'quantity': r.quantity_approved} for r in requisitions]
            df = pd.DataFrame(data).groupby('date').sum().reset_index()
            df['date_ordinal'] = df['date'].apply(lambda x: x.toordinal())

            X = df[['date_ordinal']]
            y = df['quantity']

            model = LinearRegression()
            model.fit(X, y)

            future_dates = [today + timedelta(days=i) for i in range(1, forecast_days + 1)]
            future_ordinals = np.array([d.toordinal() for d in future_dates]).reshape(-1, 1)
            forecasted_usage = model.predict(future_ordinals)
            total_forecasted = max(0, forecasted_usage.sum())
            avg_daily_forecast = total_forecasted / forecast_days
            days_left = inv.stock_on_hand / avg_daily_forecast if avg_daily_forecast > 0 else float('inf')
        else:
            total_forecasted = 0
            avg_daily_forecast = 0
            days_left = float('inf')

        forecast_results.append({
            'inventory_id': inv.inventory_id,
            'branch': branch_obj.name,
            'item': item.name,
            'stock_on_hand': inv.stock_on_hand,
            'forecasted_30d_usage': round(total_forecasted, 1),
            'avg_daily_usage': round(avg_daily_forecast, 2),
            'days_left': round(days_left, 1)
        })

    return render(request, "main/inventory.html", {
        "branch_name": branch_name,
        "employee_id": employee_id,
        "categories": categories,
        "suppliers": suppliers,
        "inventories": inventories,
        "employee": employee,

        # Stats (now always defined)
        "total_items": total_items,
        "low_stock": low_stock,
        "pending_deliveries": pending_deliveries,
        
        # Incoming deliveries data
        "incoming_pos": incoming_pos,
        "delivered_pos": delivered_pos,
        
        # NEW: Receiving inspection data
        "receiving_inspection_pos": receiving_inspection_pos,
        "awaiting_approval_pos": awaiting_approval_pos,
        "today": timezone.now(),
        "forecast_results": forecast_results,  # <-- pass forecasts to template
    })

def mark_as_delivered(request, po_id):
    if request.method != 'POST':
        return redirect('inventory_dashboard')
    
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
            return redirect('inventory_dashboard')
        
        # Check if DR number already exists
        if DeliveryReceipt.objects.filter(dr_number=dr_number).exists():
            messages.error(request, f'Delivery Receipt #{dr_number} already exists.')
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
        
        messages.success(request, f'PO #{po.po_id} marked as delivered successfully!')
        
    except PurchaseOrder.DoesNotExist:
        messages.error(request, 'Purchase order not found.')
    except Exception as e:
        logger.error(f"Error marking PO as delivered: {str(e)}")
        messages.error(request, f'Error marking as delivered: {str(e)}')
    
    return redirect('inventory_dashboard')

def purchase_order_dashboard(request):
    employee_id = request.session.get("employee_id")
    if not employee_id:
        return redirect('login')

    try:
        employee = Employee.objects.get(employee_id=employee_id)
        branch = employee.branch

        # UPDATED: Active orders now include supplier_confirmed status
        active_orders = PurchaseOrder.objects.filter(
            branch=branch, 
            status__in=['Pending', 'Ordered', 'supplier_confirmed']  # ADDED supplier_confirmed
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

        # All purchase orders created by this employee - for Purchase Orders section
        purchase_orders = PurchaseOrder.objects.filter(created_by=employee).select_related('supplier').order_by('-created_at')

        # ENHANCED: Get ALL POs for the branch with related data AND include log data
        po_logs = PurchaseOrder.objects.filter(branch=branch)\
            .select_related('supplier', 'created_by', 'approved_by')\
            .prefetch_related('logs', 'logs__action_by')\
            .order_by('-created_at')
        # ALL purchase orders for this branch - for PO Logs section
        # Get PO logs with related data
        from ..models import POLog
        po_logs = POLog.objects.filter(
            purchase_order__branch=branch
        ).select_related(
            'purchase_order', 
            'purchase_order__supplier', 
            'action_by'
        ).order_by('-created_at')

        # Debug print to console
        print(f"DEBUG - PO Logs count: {po_logs.count()}")
        print(f"DEBUG - Purchase Orders count: {purchase_orders.count()}")
        print(f"DEBUG - Branch: {branch.name}")

        # Print log details for debugging - FIXED VERSION
        for log in po_logs:
            # Access the related PurchaseOrder through the foreign key
            po = log.purchase_order
            print(f"PO #{po.po_id} - Status: {po.status} - Logs: {po.logs.count()}")
            print(f"  - Log: {log.action} by {log.action_by} at {log.created_at}")

        # Suppliers (for create PO form)
        suppliers = Supplier.objects.filter(is_active=True)

        # Approved requisitions for create PO
        approved_requisitions = Requisition.objects.filter(status='Approved', branch=branch).order_by('-created_at')

        # UPDATED: Supplier Responses Data - now includes all supplier response statuses
        sent_to_supplier_pos = PurchaseOrder.objects.filter(
            branch=branch, 
            status__in=['sent_to_supplier', 'supplier_confirmed', 'supplier_declined']  # UPDATED
        ).select_related('supplier').order_by('-approved_at')
        
        # UPDATED: Response statistics using new statuses
        sent_to_supplier_count = sent_to_supplier_pos.filter(status='sent_to_supplier').count()
        accepted_count = sent_to_supplier_pos.filter(status='supplier_confirmed').count()  # UPDATED
        rejected_count = sent_to_supplier_pos.filter(status='supplier_declined').count()   # UPDATED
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
            'po_logs': po_logs,  # This now includes log data
            
            # UPDATED: Supplier Responses data with new statuses
            'sent_to_supplier_pos': sent_to_supplier_pos,
            'sent_to_supplier_count': sent_to_supplier_count,
            'accepted_count': accepted_count,
            'rejected_count': rejected_count,
            'pending_response_count': pending_response_count,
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