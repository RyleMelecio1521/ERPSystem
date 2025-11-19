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
        .then(res => res.json())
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
                
                // Populate items
                const itemsContainer = document.getElementById('detail-items');
                itemsContainer.innerHTML = '';
                
                // Add header row
                const headerRow = document.createElement('div');
                headerRow.className = 'summary-item-row header';
                headerRow.style.display = 'grid';
                headerRow.style.gridTemplateColumns = '2fr 1fr 1fr 1fr';
                headerRow.style.fontWeight = 'bold';
                headerRow.style.borderBottom = '2px solid #ddd';
                headerRow.style.paddingBottom = '8px';
                headerRow.innerHTML = `<div>Item Name</div><div>Quantity</div><div>Unit Cost</div><div>Total</div>`;
                itemsContainer.appendChild(headerRow);
                
                // Add items
                let totalCost = 0;
                req.items.forEach(item => {
                    const itemTotal = item.quantity * item.unit_cost;
                    totalCost += itemTotal;
                    
                    const itemRow = document.createElement('div');
                    itemRow.className = 'summary-item-row';
                    itemRow.style.display = 'grid';
                    itemRow.style.gridTemplateColumns = '2fr 1fr 1fr 1fr';
                    itemRow.style.padding = '8px 0';
                    itemRow.style.borderBottom = '1px solid #eee';
                    itemRow.innerHTML = `
                        <div>${item.item_name}</div>
                        <div>${item.quantity}</div>
                        <div>$${item.unit_cost.toFixed(2)}</div>
                        <div>$${itemTotal.toFixed(2)}</div>
                    `;
                    itemsContainer.appendChild(itemRow);
                });
                
                document.getElementById('detail-total-cost').textContent = `$${totalCost.toFixed(2)}`;
                
                // Show modal
                document.getElementById('viewRequisitionModal').style.display = 'block';
            } else {
                alert('Failed to load requisition details.');
            }
        })
        .catch(err => {
            console.error('Error fetching details:', err);
            alert('Error loading requisition details.');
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