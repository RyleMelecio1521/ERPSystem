import random
from datetime import timedelta
from django.utils import timezone
import django
import os

# Setup Django environment if running standalone
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "finalproject.settings")
django.setup()

from main.models import (
    Branch, Employee, Category, Item, Inventory,
    Supplier, Requisition, RequisitionItem, PurchaseOrder, PurchaseOrderItem
)

# ---------------------
# 1. Branches
# ---------------------
branch_names = ['Main Warehouse', 'North Branch', 'South Branch']
branches = []
for name in branch_names:
    b, _ = Branch.objects.get_or_create(name=name, location=f"{name} Address")
    branches.append(b)

# ---------------------
# 2. Employees
# ---------------------
roles = ['SuperAdmin','Admin','Manager','Inventory officer','Purchase_officer','Staff']
departments = ['Inventory','Purchasing','Accounting','HR','IT','Sales']
employees = []

for branch in branches:
    for i in range(3):
        e, _ = Employee.objects.get_or_create(
            branch=branch,
            username=f"{branch.name[:3]}_user{i}",
            password_hash='123',
            first_name=f"First{i}",
            last_name=f"Last{i}",
            email=f"{branch.name[:3]}_user{i}@company.com",
            department=random.choice(departments),
            role=random.choice(roles)
        )
        employees.append(e)

# ---------------------
# 3. Categories
# ---------------------
category_names = ['Stationery', 'Electronics', 'Cleaning Supplies', 'Safety Gear']
categories = []
for name in category_names:
    c, _ = Category.objects.get_or_create(name=name)
    categories.append(c)

# ---------------------
# 4. Items
# ---------------------
items_data = [
    ('Pen', 'Blue ballpoint pen', 'pcs', 5),
    ('Notebook', 'A4 ruled notebook', 'pcs', 50),
    ('Laptop', '15-inch laptop', 'unit', 40000),
    ('Mouse', 'Wireless mouse', 'pcs', 500),
    ('Hand Sanitizer', '500ml bottle', 'pcs', 150),
    ('Safety Helmet', 'Yellow helmet', 'pcs', 800)
]
items = []
for name, desc, unit, cost in items_data:
    c = random.choice(categories)
    i, _ = Item.objects.get_or_create(
        name=name,
        description=desc,
        unit=unit,
        unit_cost=cost,
        category=c
    )
    items.append(i)

# ---------------------
# 5. Inventory per branch
# ---------------------
for branch in branches:
    for item in items:
        qty = random.randint(5, 100)
        Inventory.objects.get_or_create(branch=branch, item=item, defaults={'quantity': qty, 'stock_on_hand': qty})

# ---------------------
# 6. Suppliers
# ---------------------
supplier_names = ['Supplier A', 'Supplier B', 'Supplier C']
suppliers = []
for name in supplier_names:
    s, _ = Supplier.objects.get_or_create(
        name=name,
        contact_person=f"{name} Contact",
        email=f"{name.replace(' ','').lower()}@mail.com",
        phone_number=f"0917{random.randint(1000000,9999999)}",
        address=f"{name} Address"
    )
    suppliers.append(s)

# ---------------------
# 7. Requisitions + Items (some approved)
# ---------------------
requisitions = []
for _ in range(20):
    branch = random.choice(branches)
    requested_by = random.choice(employees)
    req_date = timezone.now() - timedelta(days=random.randint(0, 60))
    r = Requisition.objects.create(
        title=None,
        branch=branch,
        requested_by=requested_by,
        requisition_type=random.choice(['IN','OUT']),
        created_at=req_date,
        status=random.choice(['Pending', 'Approved'])  # Some already approved
    )
    requisitions.append(r)

    for _ in range(random.randint(1,5)):
        item = random.choice(items)
        qty_requested = random.randint(1,20)
        qty_approved = qty_requested if r.status == 'Approved' else None
        approved_at = req_date + timedelta(days=1) if r.status == 'Approved' else None

        RequisitionItem.objects.create(
            requisition=r,
            item=item,
            quantity_requested=qty_requested,
            quantity_approved=qty_approved,
            approved_at=approved_at
        )

# ---------------------
# 8. Purchase Orders (linked to approved requisitions)
# ---------------------
for req in requisitions:
    if req.status != 'Approved':
        continue  # Only create PO for approved requisitions

    po = PurchaseOrder.objects.create(
        status='Approved',
        branch=req.branch,
        supplier=random.choice(suppliers),
        requisition=req,
        total_amount=sum([ri.quantity_approved*ri.item.unit_cost for ri in req.items.all()]),
        created_by=req.requested_by,
        approved_at=req.created_at + timedelta(days=1),
        approved_by=random.choice(employees)
    )

    for ri in req.items.all():
        PurchaseOrderItem.objects.create(
            purchase_order=po,
            item=ri.item,
            quantity_ordered=ri.quantity_approved,
            unit_cost=ri.item.unit_cost,
            total_cost=(ri.quantity_approved * ri.item.unit_cost) if ri.quantity_approved else 0
        )

print("✅ Sample data seeded with approved requisitions and POs!")
