from django.conf import settings
from django.db import models
from django.contrib.auth.hashers import make_password, check_password
from django.contrib.auth.models import User
from django.utils import timezone



class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    branch = models.CharField(max_length=100, blank=True, null=True)
    role = models.CharField(max_length=50, blank=True, null=True)


class Branch(models.Model):
    branch_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)
    location = models.CharField(max_length=255, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

class Employee(models.Model):
    ROLE_CHOICES = [
        ('SuperAdmin', 'Super Admin'),
        ('Admin', 'Admin'),
        ('Manager', 'Manager'),
        ('Inventory_officer', 'Inventory_officer'),
        ('Purchase_officer', 'Purchase_officer'),
        ('Staff', 'Staff'),
    ]

    DEPARTMENT_CHOICES = [
        ('Inventory', 'Inventory'),
        ('Purchasing', 'Purchasing'),
        ('Accounting', 'Accounting'),
        ('HR', 'Human Resources'),
        ('IT', 'IT'),
        ('Sales', 'Sales'),
    ]

    LEVEL_CHOICES = [
        (1, 'Level 1'),
        (2, 'Level 2'),
        (3, 'Level 3'),
    ]

    employee_id = models.AutoField(primary_key=True)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE)
    username = models.CharField(max_length=100, unique=True)
    password_hash = models.TextField()
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField(unique=True, max_length=150)
    department = models.CharField(max_length=50, choices=DEPARTMENT_CHOICES, default='Inventory')
    role = models.CharField(max_length=50, choices=ROLE_CHOICES)
    access_level = models.IntegerField(choices=LEVEL_CHOICES, default=1)
    delete_level = models.IntegerField(choices=LEVEL_CHOICES, default=1)
    created_at = models.DateTimeField(auto_now_add=True)


    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.role})"

    def set_password(self, raw_password):
        """Hash and set the password."""
        self.password_hash = make_password(raw_password)

    def check_password(self, raw_password):
        """Check if the given password matches the stored hash."""
        return check_password(raw_password, self.password_hash)

    def save(self, *args, **kwargs):
        # Only hash if it's not already hashed
        if self.password_hash and not self.password_hash.startswith("pbkdf2_"):
            self.password_hash = make_password(self.password_hash)
        super().save(*args, **kwargs)

class Activity(models.Model):
    actor_user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    actor_employee = models.ForeignKey('Employee', null=True, blank=True, on_delete=models.SET_NULL)
    verb = models.CharField(max_length=100)          # e.g. "Registered", "Approved", "Created"
    description = models.TextField(blank=True)       # optional detail like "New User Registered: John Doe"
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        who = self.actor_employee or self.actor_user or 'System'
        return f"{who} {self.verb} - {self.created_at:%Y-%m-%d %H:%M}"


# ----------------------------
# Added models (based on your schema, with corrected relationships)
# ----------------------------

class Category(models.Model):
    category_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, null=True)

    class Meta:
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class Item(models.Model):
    STATUS_CHOICES = [
        ('Pending', 'Pending Approval'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
    ]

    item_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    unit = models.CharField(max_length=50, blank=True, null=True)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.SET_NULL)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')

    def __str__(self):
        return f"{self.name} ({self.status})"

    # Added compatibility alias used by templates expecting `item.item_name`
    @property
    def item_name(self):
        return self.name
    
    def save(self, *args, **kwargs):
        
        if not self.item_id:
            super().save(*args, **kwargs)
        else:
            super().save(*args, **kwargs)


class Supplier(models.Model):
    supplier_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255)
    contact_person = models.CharField(max_length=255, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    phone_number = models.CharField(max_length=50, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class SupplierItem(models.Model):
    """Supplier offers an item with a given unit cost and lead time."""
    supplier_item_id = models.AutoField(primary_key=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name='supplier_items')
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name='supplier_items')
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2)
    lead_time_days = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('supplier', 'item')

    def __str__(self):
        return f"{self.supplier.name} - {self.item.name}"


class Inventory(models.Model):
    inventory_id = models.AutoField(primary_key=True)
    quantity = models.PositiveIntegerField(default=0)

    stock_on_hand = models.PositiveIntegerField(default=0)

    updated_at = models.DateTimeField(auto_now=True)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='inventories')
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name='inventories')

    class Meta:
        unique_together = ('branch', 'item')
        verbose_name_plural = "inventories"

    def __str__(self):
        return f"{self.item.name} @ {self.branch.name}: {self.quantity}"


class Requisition(models.Model):
    requisition_id = models.AutoField(primary_key=True)
    title = models.CharField(max_length=255, blank=True, null=True)
    status = models.CharField(max_length=50, default='Pending')   # e.g., Pending, Approved, Rejected, Edited
    remarks = models.TextField(blank=True, null=True)
    priority_level = models.CharField(max_length=20, default='')
    needed_by = models.DateField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(blank=True, null=True)
    approved_by = models.ForeignKey(Employee, null=True, blank=True, on_delete=models.SET_NULL, related_name='approved_requisitions')
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='requisitions')
    requested_by = models.ForeignKey(Employee, null=True, blank=True, on_delete=models.SET_NULL, related_name='requested_requisitions')

    STOCK_TYPE_CHOICES = [
    ('IN', 'Stock In'),
    ('OUT', 'Stock Out'),
    ]

    requisition_type = models.CharField(
        max_length=3,
        choices=STOCK_TYPE_CHOICES,
        default='IN'
    )

    total_cost = models.DecimalField(
        max_digits=14, 
        decimal_places=2, 
        default=0.00,
        verbose_name="Total Cost"
    )
    
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(blank=True, null=True)
    deleted_by = models.ForeignKey(Employee, null=True, blank=True, on_delete=models.SET_NULL, related_name='deleted_requisitions')
    deletion_reason = models.TextField(blank=True, null=True)
    
    # UPDATED FIELD NAMES FOR MANAGER EDITS
    manager_notes = models.TextField(blank=True, null=True, verbose_name="Manager Edit Notes")
    edited_by_manager = models.ForeignKey(Employee, null=True, blank=True, on_delete=models.SET_NULL, related_name='edited_requisitions_by_manager')
    edited_at = models.DateTimeField(blank=True, null=True)
    edit_history = models.JSONField(default=list, blank=True, null=True, verbose_name="Edit History")
    def __str__(self):
        return f"Requisition-{self.requisition_id} ({self.branch.name})"
    
    @property
    def calculated_total(self):
        """Calculate total cost from items (read-only) - for backward compatibility"""
        total = 0
        if self.pk:  # Only calculate if instance has been saved
            for item in self.items.all():
                item_cost = item.quantity_requested * item.item.unit_cost
                total += item_cost
        return total
    
    def save(self, *args, **kwargs):
        # Auto-generate title if not provided
        if not self.title:
            if self.requisition_id:
                self.title = f"Requisition #{self.requisition_id}"
            else:
                self.title = "New Requisition"
        
        super().save(*args, **kwargs)


class RequisitionItem(models.Model):
    requisition_item_id = models.AutoField(primary_key=True)
    quantity_requested = models.PositiveIntegerField()
    quantity_approved = models.PositiveIntegerField(null=True, blank=True)
    remarks = models.TextField(blank=True, null=True)
    approved_at = models.DateTimeField(blank=True, null=True)
    requisition = models.ForeignKey(Requisition, on_delete=models.CASCADE, related_name='items')
    item = models.ForeignKey(Item, on_delete=models.CASCADE)
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, null=True, blank=True)  # NEW FIELD
    def __str__(self):
        return f"{self.item.name} x {self.quantity_requested} (Req {self.requisition.requisition_id})"


class PurchaseOrder(models.Model):
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Approved', 'Approved'),
        ('sent_to_supplier', 'Sent to Supplier'),
        ('supplier_confirmed', 'Supplier Confirmed'),
        ('supplier_declined', 'Supplier Declined'),
        ('Ordered', 'Ordered'),
        ('delivered_for_inspection', 'Delivered - For Receiving Inspection'),  # NEW STATUS
        ('awaiting_receiving_approval', 'Awaiting Receiving Approval'),  # NEW
        ('partially_received', 'Partially Received'),  # NEW
        ('fully_received', 'Fully Received'),  # NEW
        ('Received', 'Received'),
        ('Cancelled', 'Cancelled'),
    ]
    
    po_id = models.AutoField(primary_key=True)
    status = models.CharField(max_length=50, choices=STATUS_CHOICES, default='Pending')
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    remarks = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(blank=True, null=True)

    expected_delivery_date = models.DateField(blank=True, null=True)
    payment_terms = models.CharField(max_length=255, blank=True, null=True)
    delivery_address = models.TextField(blank=True, null=True)
    shipping_method = models.CharField(max_length=255, blank=True, null=True)
    po_notes = models.TextField(blank=True, null=True)

    requisition = models.ForeignKey(Requisition, null=True, blank=True, on_delete=models.SET_NULL, related_name='purchase_orders')
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='purchase_orders')
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name='purchase_orders')
    created_by = models.ForeignKey(Employee, null=True, blank=True, on_delete=models.SET_NULL, related_name='created_pos')
    approved_by = models.ForeignKey(Employee, null=True, blank=True, on_delete=models.SET_NULL, related_name='approved_pos')

    supplier_response = models.CharField(
        max_length=20, 
        choices=[('pending', 'Pending'), ('accepted', 'Accepted'), ('rejected', 'Rejected')],
        default='pending'
    )
    supplier_response_date = models.DateTimeField(null=True, blank=True)
    supplier_notes = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"PO-{self.po_id} ({self.supplier.name})"
    
class DeliveryReceipt(models.Model):
    delivery_receipt_id = models.AutoField(primary_key=True)
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name='delivery_receipts')
    dr_number = models.CharField(max_length=100, unique=True)  # Delivery Receipt Number
    delivery_date = models.DateField()
    shipping_cost = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    reference_number = models.CharField(max_length=200, blank=True, null=True)
    attached_file = models.FileField(upload_to='delivery_receipts/', null=True, blank=True)
    received_by = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True, related_name='delivery_receipts')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"DR#{self.dr_number} - PO#{self.purchase_order.po_id}"


class PurchaseOrderItem(models.Model):
    po_item_id = models.AutoField(primary_key=True)
    quantity_ordered = models.PositiveIntegerField()
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2)
    total_cost = models.DecimalField(max_digits=14, decimal_places=2)
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name='items')
    item = models.ForeignKey(Item, on_delete=models.CASCADE)

    def save(self, *args, **kwargs):
        # keep total_cost in sync if not provided
        if not self.total_cost:
            self.total_cost = (self.unit_cost or 0) * (self.quantity_ordered or 0)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"POItem-{self.po_item_id} {self.item.name} x {self.quantity_ordered}"
    
class POLog(models.Model):
    ACTION_CHOICES = [
        ('Created', 'Created'),
        ('Edited', 'Edited'),
        ('Approved', 'Approved'),
        ('Ordered', 'Ordered'),
        ('Completed', 'Completed'),
        ('Cancelled', 'Cancelled'),
    ]

    log_id = models.AutoField(primary_key=True)
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name='logs')
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    action_by = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True, related_name='po_logs')
    description = models.TextField(blank=True, null=True)
    changes = models.JSONField(default=dict, blank=True)  # Store what was changed
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"PO-{self.purchase_order.po_id} {self.action} by {self.action_by}"

    class Meta:
        ordering = ['-created_at']


class Receiving(models.Model):
    receiving_id = models.AutoField(primary_key=True)
    received_date = models.DateTimeField(auto_now_add=True)
    remarks = models.TextField(blank=True, null=True)
    delivery = models.ForeignKey('Delivery', null=True, blank=True, on_delete=models.SET_NULL, related_name='receivings')
    received_by = models.ForeignKey(Employee, null=True, blank=True, on_delete=models.SET_NULL, related_name='receivings')

    def __str__(self):
        return f"Receiving-{self.receiving_id}"


class ReceivingItem(models.Model):
    receiving_item_id = models.AutoField(primary_key=True)
    quantity_received = models.PositiveIntegerField()
    receiving = models.ForeignKey(Receiving, on_delete=models.CASCADE, related_name='items')
    item = models.ForeignKey(Item, on_delete=models.CASCADE)

    def __str__(self):
        return f"Received {self.quantity_received} x {self.item.name}"


class Delivery(models.Model):
    delivery_id = models.AutoField(primary_key=True)
    delivered_at = models.DateTimeField(auto_now_add=True)
    remarks = models.TextField(blank=True, null=True)
    received_by = models.ForeignKey(Employee, null=True, blank=True, on_delete=models.SET_NULL, related_name='deliveries_received')
    po = models.ForeignKey(PurchaseOrder, null=True, blank=True, on_delete=models.SET_NULL, related_name='deliveries')

    def __str__(self):
        return f"Delivery-{self.delivery_id}"


class DeliveryItem(models.Model):
    delivery_item_id = models.AutoField(primary_key=True)
    quantity_delivered = models.PositiveIntegerField()
    quantity_damaged = models.PositiveIntegerField(default=0)
    remarks = models.TextField(blank=True, null=True)
    delivery = models.ForeignKey(Delivery, on_delete=models.CASCADE, related_name='items')
    item = models.ForeignKey(Item, on_delete=models.CASCADE)

    def __str__(self):
        return f"DeliveryItem-{self.delivery_item_id} {self.item.name}"


class Return(models.Model):
    return_id = models.AutoField(primary_key=True)
    return_date = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=50, default='Pending')
    remarks = models.TextField(blank=True, null=True)
    supplier = models.ForeignKey(Supplier, null=True, blank=True, on_delete=models.SET_NULL, related_name='returns')
    delivery = models.ForeignKey(Delivery, null=True, blank=True, on_delete=models.SET_NULL, related_name='returns')

    def __str__(self):
        return f"Return-{self.return_id}"


class ReturnItem(models.Model):
    return_item_id = models.AutoField(primary_key=True)
    reason = models.TextField(blank=True, null=True)
    quantity_returned = models.PositiveIntegerField()
    return_ref = models.ForeignKey(Return, on_delete=models.CASCADE, related_name='items')
    item = models.ForeignKey(Item, on_delete=models.CASCADE)

    def __str__(self):
        return f"ReturnItem-{self.return_item_id} {self.item.name}"
    
class ReceivingInspection(models.Model):
    STATUS_CHOICES = [
        ('in_progress', 'In Progress'),
        ('submitted', 'Submitted - Awaiting Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]

    inspection_id = models.AutoField(primary_key=True)
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name='receiving_inspections')
    inspected_by = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True, related_name='conducted_inspections')
    inspected_date = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='in_progress')
    notes = models.TextField(blank=True, null=True)
    
    # Return slip details
    return_slip_generated = models.BooleanField(default=False)
    return_slip_number = models.CharField(max_length=100, blank=True, null=True)
    return_notes = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"Inspection-{self.inspection_id} for PO-{self.purchase_order.po_id}"

class ReceivingInspectionItem(models.Model):
    STATUS_CHOICES = [
        ('good', 'Good'),
        ('returned', 'Returned'),
        ('partial', 'Partial'),
        ('over', 'Over'),
        ('under', 'Under'),
        ('missing', 'Missing'),
        ('pending', 'Pending'),
    ]

    inspection_item_id = models.AutoField(primary_key=True)
    inspection = models.ForeignKey(ReceivingInspection, on_delete=models.CASCADE, related_name='items')
    po_item = models.ForeignKey(PurchaseOrderItem, on_delete=models.CASCADE, related_name='inspection_items')
    
    # Inspection details
    ordered_quantity = models.PositiveIntegerField()
    delivered_quantity = models.PositiveIntegerField()
    accepted_quantity = models.PositiveIntegerField(default=0)
    returned_quantity = models.PositiveIntegerField(default=0)
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    return_reason = models.TextField(blank=True, null=True)
    notes = models.TextField(blank=True, null=True)

    def save(self, *args, **kwargs):
        # Auto-calculate quantities based on status
        if self.status == 'good':
            self.accepted_quantity = self.delivered_quantity
            self.returned_quantity = 0
        elif self.status == 'returned':
            self.accepted_quantity = 0
            self.returned_quantity = self.delivered_quantity
        elif self.status == 'partial':
            # For partial returns, accepted + returned should equal delivered
            if self.accepted_quantity + self.returned_quantity != self.delivered_quantity:
                self.accepted_quantity = self.delivered_quantity - self.returned_quantity
        
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.po_item.item.name} - {self.status}"

class ReturnSlip(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('sent_to_supplier', 'Sent to Supplier'),
    ]

    return_slip_id = models.AutoField(primary_key=True)
    return_slip_number = models.CharField(max_length=100, unique=True)
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name='return_slips')
    inspection = models.ForeignKey(ReceivingInspection, on_delete=models.CASCADE, related_name='return_slips')
    created_by = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True, related_name='created_return_slips')
    created_date = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    reason = models.TextField(blank=True, null=True)
    approved_by = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_return_slips')
    approved_date = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        # Generate unique return slip number if not provided
        if not self.return_slip_number:
            from datetime import datetime
            import random
            base_number = f"RS-{self.purchase_order.po_id}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            self.return_slip_number = base_number
            
            # Check for duplicates and append random number if needed
            counter = 1
            while ReturnSlip.objects.filter(return_slip_number=self.return_slip_number).exists():
                self.return_slip_number = f"{base_number}-{random.randint(1000, 9999)}"
                counter += 1
                if counter > 10:  # Safety limit
                    raise ValueError("Could not generate unique return slip number")
        
        super().save(*args, **kwargs)

    def __str__(self):
        return f"ReturnSlip-{self.return_slip_number}"

class ReturnSlipItem(models.Model):
    return_slip_item_id = models.AutoField(primary_key=True)
    return_slip = models.ForeignKey(ReturnSlip, on_delete=models.CASCADE, related_name='items')
    inspection_item = models.ForeignKey(ReceivingInspectionItem, on_delete=models.CASCADE, related_name='return_slip_items')
    quantity = models.PositiveIntegerField()
    reason = models.TextField()

    def __str__(self):
        return f"{self.inspection_item.po_item.item.name} x {self.quantity}"


class TempAccess(models.Model):
    access_id = models.AutoField(primary_key=True)
    access_name = models.CharField(max_length=100)
    
    def __str__(self):
        return self.access_name

class Document(models.Model):
    # Optional explicit DOC_ID if needed
    doc_id = models.CharField(max_length=50, unique=True, blank=True, null=True)

    # Auto-generated DOC_CODE
    doc_name = models.CharField(max_length=50, unique=True)  # (category abbreviation)-(YYYYMMDD)-(sequential number)

    # Document category
    DOC_CATEGORY_CHOICES = [
        ("Contracts", "Contracts"),
        ("Invoices", "Invoices"),
        ("Purchase Orders", "Purchase Orders"),
        ("HR Documents", "HR Documents"),
        ("Financial Reports", "Financial Reports"),
        ("Memorandum", "Memorandum"),
        ("Letters", "Letters"),
        ("Receipts", "Receipts"),
        ("Legal Documents", "Legal Documents"),
        ("Client Files", "Client Files"),
        ("Project Documents", "Project Documents"),
        ("Policies & Procedures", "Policies & Procedures"),
    ]
    doc_category = models.CharField(max_length=50, choices=DOC_CATEGORY_CHOICES)

    # Document date
    doc_date = models.DateField()

    # File upload
    doc_file = models.FileField(upload_to='documents/')

    # Auto-filled fields
    doc_path = models.CharField(max_length=500, blank=True)
    doc_size = models.CharField(max_length=20, blank=True)

    # Physical location
    doc_location = models.CharField(max_length=200, blank=True)

    # Status
    STATUS_CHOICES = [
        ("Archived", "Archived"),
        ("For Review", "For Review"),
        ("Rejected", "Rejected"),
        ("Approved", "Approved"),
    ]
    doc_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="For Review")

    # Timestamps
    uploaded_at = models.DateTimeField(auto_now_add=True)

    # Relationships - using your existing Employee model
    uploaded_by = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True, related_name="uploads")
    approved_by = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True, blank=True, related_name="approvals")

    doc_access = models.ForeignKey(
        TempAccess,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    def save(self, *args, **kwargs):
        # Auto fill path and size from uploaded file
        if self.doc_file:
            self.doc_path = self.doc_file.name
            self.doc_size = f"{self.doc_file.size / 1024:.2f} KB"
            
        # Auto-generate doc_name if not provided
        if not self.doc_name:
            category_abbr = ''.join(word[0] for word in self.doc_category.split()[:3]).upper()
            date_str = self.doc_date.strftime('%Y%m%d') if self.doc_date else timezone.now().strftime('%Y%m%d')
            sequential = Document.objects.filter(
                doc_category=self.doc_category,
                doc_date=self.doc_date
            ).count() + 1
            self.doc_name = f"{category_abbr}-{date_str}-{sequential:03d}"
            
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.doc_name} - {self.doc_category}"

class StockOverrideRequest(models.Model):
    inventory = models.ForeignKey(Inventory, on_delete=models.CASCADE)
    requested_by = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True)
    new_quantity = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=[('Pending','Pending'),('Approved','Approved'),('Rejected','Rejected')], default='Pending')
    created_at = models.DateTimeField(auto_now_add=True)
    approved_by = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_overrides')
    approved_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.inventory.item.name} override by {self.requested_by}"

class PurchaseOrderPDF(models.Model):
    po = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name="pdfs")
    pdf_file = models.FileField(upload_to='po_pdfs/')
    created_at = models.DateTimeField(auto_now_add=True)