from django.conf import settings
from django.db import models
from django.contrib.auth.hashers import make_password, check_password
from django.contrib.auth.models import User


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
        ('Inventory officer', 'Inventory officer'),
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
    status = models.CharField(max_length=50, default='Pending')   # e.g., Pending, Approved, Rejected
    remarks = models.TextField(blank=True, null=True)
    priority_level = models.CharField(max_length=20, default='')
    needed_by = models.DateField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(blank=True, null=True)
    approved_by = models.ForeignKey(Employee, null=True, blank=True, on_delete=models.SET_NULL, related_name='approved_requisitions')
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='requisitions')  # fix: requisition references branch
    requested_by = models.ForeignKey(Employee, null=True, blank=True, on_delete=models.SET_NULL, related_name='requested_requisitions')
    
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(blank=True, null=True)
    deleted_by = models.ForeignKey(Employee, null=True, blank=True, on_delete=models.SET_NULL, related_name='deleted_requisitions')
    deletion_reason = models.TextField(blank=True, null=True)
    
    def __str__(self):
        return f"Requisition-{self.requisition_id} ({self.branch.name})"
    
    @property
    def total_cost(self):
        total = 0
        for item in self.items.all():
            item_cost = item.quantity_requested * item.item.unit_cost
            total += item_cost
        return total


class RequisitionItem(models.Model):
    requisition_item_id = models.AutoField(primary_key=True)
    quantity_requested = models.PositiveIntegerField()
    quantity_approved = models.PositiveIntegerField(null=True, blank=True)
    remarks = models.TextField(blank=True, null=True)
    approved_at = models.DateTimeField(blank=True, null=True)
    requisition = models.ForeignKey(Requisition, on_delete=models.CASCADE, related_name='items')
    item = models.ForeignKey(Item, on_delete=models.CASCADE)

    def __str__(self):
        return f"{self.item.name} x {self.quantity_requested} (Req {self.requisition.requisition_id})"


class PurchaseOrder(models.Model):
    po_id = models.AutoField(primary_key=True)
    status = models.CharField(max_length=50, default='Pending')  # e.g., Pending, Ordered, Received, Cancelled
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

    def __str__(self):
        return f"PO-{self.po_id} ({self.supplier.name})"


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


class DocumentFile(models.Model):
    document_file_id = models.AutoField(primary_key=True)
    file_name = models.CharField(max_length=512)
    file = models.FileField(upload_to='documents/')
    file_type = models.CharField(max_length=100, blank=True, null=True)
    category = models.CharField(max_length=100, blank=True, null=True)
    year = models.PositiveIntegerField(blank=True, null=True)
    document_type = models.CharField(max_length=100, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    file_size = models.PositiveIntegerField(blank=True, null=True)  # store bytes
    is_active = models.BooleanField(default=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    uploaded_by = models.ForeignKey(Employee, null=True, blank=True, on_delete=models.SET_NULL, related_name='uploaded_documents')
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.SET_NULL, related_name='documents')

    def __str__(self):
        return self.file_name


class DocumentTracking(models.Model):
    document_tracking_id = models.AutoField(primary_key=True)
    action = models.CharField(max_length=50)  # e.g., UPLOAD, DELETE, ADD, VIEW
    remarks = models.TextField(blank=True, null=True)
    document_file = models.ForeignKey(DocumentFile, on_delete=models.CASCADE, related_name='trackings')
    performed_by = models.ForeignKey(Employee, null=True, blank=True, on_delete=models.SET_NULL, related_name='document_actions')
    branch = models.ForeignKey(Branch, null=True, blank=True, on_delete=models.SET_NULL, related_name='document_trackings')
    performed_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.action} on {self.document_file.file_name} by {self.performed_by}"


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