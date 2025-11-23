// Manager Dashboard JavaScript
document.addEventListener('DOMContentLoaded', function() {
    // View Requisition Modal functionality
    const viewModal = document.getElementById('viewRequisitionModal');
    const viewCloseBtn = viewModal.querySelector('.close');
    
    viewCloseBtn.addEventListener('click', function() {
        viewModal.style.display = 'none';
    });
    
    // Delete Requisition Modal functionality
    const deleteModal = document.getElementById('deleteRequisitionModal');
    const deleteCloseBtn = deleteModal.querySelector('.close');
    const cancelDeleteBtn = document.getElementById('cancelDelete');
    
    deleteCloseBtn.addEventListener('click', function() {
        deleteModal.style.display = 'none';
        resetDeleteForm();
    });
    
    cancelDeleteBtn.addEventListener('click', function() {
        deleteModal.style.display = 'none';
        resetDeleteForm();
    });
    
    // Close modals when clicking outside
    window.addEventListener('click', function(e) {
        if (e.target === viewModal) {
            viewModal.style.display = 'none';
        }
        if (e.target === deleteModal) {
            deleteModal.style.display = 'none';
            resetDeleteForm();
        }
    });
    
    // View requisition details
    document.querySelectorAll('.view-btn').forEach(function(btn) {
        btn.addEventListener('click', function() {
            const requisitionId = this.getAttribute('data-requisition-id');
            showRequisitionDetails(requisitionId);
        });
    });
    
    // Delete requisition - open modal
    document.querySelectorAll('.delete-btn').forEach(function(btn) {
        btn.addEventListener('click', function() {
            const requisitionId = this.getAttribute('data-requisition-id');
            openDeleteModal(requisitionId);
        });
    });
    
    // Handle delete form submission
    const deleteForm = document.getElementById('deleteRequisitionForm');
    deleteForm.addEventListener('submit', function(e) {
        const deletionReason = document.getElementById('deletion_reason').value.trim();
        if (!deletionReason) {
            e.preventDefault();
            alert('Please provide a reason for deletion.');
            return false;
        }
        // Optional: Add confirmation here if needed
        return true;
    });
});

function showRequisitionDetails(requisitionId) {
    // Fetch requisition details via AJAX
    fetch(`/dashboard/manager/requisition/details/${requisitionId}/`)
        .then(res => {
            if (!res.ok) {
                throw new Error('Network response was not ok');
            }
            return res.json();
        })
        .then(data => {
            if (data.success) {
                const req = data.requisition;
                
                // Populate header info
                document.getElementById('detail-requester').textContent = 
                    `${req.requested_by.first_name} ${req.requested_by.last_name}`;
                document.getElementById('detail-date-requested').textContent = req.created_at;
                document.getElementById('detail-priority').textContent = req.priority_level || 'N/A';
                document.getElementById('detail-title').textContent = req.remarks;
                document.getElementById('detail-date-needed').textContent = req.needed_by || 'N/A';
                document.getElementById('detail-status').textContent = req.status;
                
                // Populate items grouped by supplier
                const itemsContainer = document.getElementById('detail-items');
                itemsContainer.innerHTML = '';
                
                let overallTotal = 0;
                
                // Loop through each supplier
                req.suppliers.forEach((supplier, supplierIndex) => {
                    const supplierTotal = supplier.subtotal;
                    overallTotal += supplierTotal;
                    
                    // Create supplier section
                    const supplierSection = document.createElement('div');
                    supplierSection.className = 'supplier-section';
                    supplierSection.style.marginBottom = '20px';
                    supplierSection.style.border = '1px solid #e5e7eb';
                    supplierSection.style.borderRadius = '8px';
                    supplierSection.style.overflow = 'hidden';
                    
                    // Supplier header
                    const supplierHeader = document.createElement('div');
                    supplierHeader.className = 'supplier-header';
                    supplierHeader.style.background = '#f8fafc';
                    supplierHeader.style.padding = '12px 16px';
                    supplierHeader.style.borderBottom = '1px solid #e5e7eb';
                    supplierHeader.style.fontWeight = 'bold';
                    supplierHeader.style.display = 'flex';
                    supplierHeader.style.justifyContent = 'space-between';
                    supplierHeader.style.alignItems = 'center';
                    supplierHeader.innerHTML = `
                        <span>Supplier: ${supplier.supplier_name}</span>
                        <span style="color: #059669;">Subtotal: $${parseFloat(supplierTotal).toFixed(2)}</span>
                    `;
                    supplierSection.appendChild(supplierHeader);
                    
                    // Items table for this supplier
                    const itemsTable = document.createElement('div');
                    
                    // Header row
                    const headerRow = document.createElement('div');
                    headerRow.className = 'summary-item-row header';
                    headerRow.style.display = 'grid';
                    headerRow.style.gridTemplateColumns = '2fr 1fr 1fr 1fr 1fr 1fr';
                    headerRow.style.fontWeight = 'bold';
                    headerRow.style.padding = '12px 16px';
                    headerRow.style.borderBottom = '1px solid #e5e7eb';
                    headerRow.style.background = '#f1f5f9';
                    headerRow.innerHTML = `
                        <div>Item Name</div>
                        <div>Category</div>
                        <div>Quantity</div>
                        <div>Unit Cost</div>
                        <div>Total</div>
                        <div>Notes</div>
                    `;
                    itemsTable.appendChild(headerRow);
                    
                    // Add items for this supplier
                    supplier.items.forEach(item => {
                        const itemRow = document.createElement('div');
                        itemRow.className = 'summary-item-row';
                        itemRow.style.display = 'grid';
                        itemRow.style.gridTemplateColumns = '2fr 1fr 1fr 1fr 1fr 1fr';
                        itemRow.style.padding = '12px 16px';
                        itemRow.style.borderBottom = '1px solid #f1f5f9';
                        itemRow.style.alignItems = 'center';
                        itemRow.innerHTML = `
                            <div>${item.item_name}</div>
                            <div>${item.category}</div>
                            <div>${item.quantity} ${item.unit}</div>
                            <div>$${parseFloat(item.unit_cost).toFixed(2)}</div>
                            <div>$${parseFloat(item.item_total).toFixed(2)}</div>
                            <div style="font-size: 0.9rem; color: #6b7280;">${item.remarks || '-'}</div>
                        `;
                        itemsTable.appendChild(itemRow);
                    });
                    
                    supplierSection.appendChild(itemsTable);
                    itemsContainer.appendChild(supplierSection);
                    
                    // Add spacing between suppliers (except last one)
                    if (supplierIndex < req.suppliers.length - 1) {
                        const spacer = document.createElement('div');
                        spacer.style.height = '16px';
                        itemsContainer.appendChild(spacer);
                    }
                });
                
                // Display overall total
                document.getElementById('detail-total-cost').textContent = `$${parseFloat(overallTotal).toFixed(2)}`;
                
                // Show modal
                document.getElementById('viewRequisitionModal').style.display = 'block';
            } else {
                alert('Failed to load requisition details: ' + (data.message || 'Unknown error'));
            }
        })
        .catch(err => {
            console.error('Error fetching details:', err);
            alert('Error loading requisition details. Check console for details.');
        });
}

function openDeleteModal(requisitionId) {
    const modal = document.getElementById('deleteRequisitionModal');
    const form = document.getElementById('deleteRequisitionForm');
    const reqIdSpan = document.getElementById('deleteReqId');
    
    reqIdSpan.textContent = '#' + requisitionId;
    form.action = `/dashboard/manager/requisition/delete/${requisitionId}/`;
    modal.style.display = 'block';
    
    // Focus on the reason textarea
    setTimeout(() => {
        document.getElementById('deletion_reason').focus();
    }, 100);
}

function resetDeleteForm() {
    document.getElementById('deletion_reason').value = '';
}