// Manager Dashboard JavaScript
document.addEventListener('DOMContentLoaded', function() {
    // View Requisition Modal functionality
    const viewModal = document.getElementById('viewRequisitionModal');
    const viewCloseBtn = viewModal.querySelector('.close');
    
    viewCloseBtn.addEventListener('click', function() {
        viewModal.style.display = 'none';
        resetEditMode();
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
            resetEditMode();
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
    
    // Edit requisition items - UPDATED
    document.querySelectorAll('.edit-btn').forEach(function(btn) {
        btn.addEventListener('click', function(e) {
            e.preventDefault();
            const requisitionId = this.getAttribute('data-requisition-id');
            
            // Set flag first, then show details
            window.autoEnterEditMode = true;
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
        return true;
    });
});

let currentRequisitionId = null;
let originalItemsData = null;

function showRequisitionDetails(requisitionId) {
    currentRequisitionId = requisitionId;
    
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
                originalItemsData = JSON.parse(JSON.stringify(req.suppliers));
                
                // Populate header info
                document.getElementById('detail-requester').textContent = 
                    `${req.requested_by.first_name} ${req.requested_by.last_name}`;
                document.getElementById('detail-date-requested').textContent = req.created_at;
                document.getElementById('detail-priority').textContent = req.priority_level || 'N/A';
                document.getElementById('detail-title').textContent = req.title || 'No title';
                document.getElementById('detail-date-needed').textContent = req.needed_by || 'N/A';
                document.getElementById('detail-type').textContent = requisition.type || 'N/A';

                
                const statusElement = document.getElementById('detail-status');
                statusElement.textContent = req.status;
                statusElement.className = `status ${req.status.toLowerCase()}`;
                
                // Show/hide edit button based on status - ALLOW EDITING FOR BOTH PENDING AND EDITED
                const editBtn = document.getElementById('editItemsBtn');
                if (req.status === 'Pending' || req.status === 'Edited') {
                    editBtn.style.display = 'block';
                    editBtn.onclick = () => enableEditMode(req.suppliers);
                    
                    // Auto-enter edit mode if flag is set (from clicking edit button in table)
                    if (window.autoEnterEditMode) {
                        setTimeout(() => {
                            enableEditMode(req.suppliers);
                            window.autoEnterEditMode = false; // Reset flag
                        }, 100);
                    }
                } else {
                    editBtn.style.display = 'none';
                }
                
                // Show edit history if exists - ENHANCED VERSION
                const editHistorySection = document.getElementById('editHistorySection');
                const editHistoryContent = document.getElementById('editHistoryContent');
                
                if (req.edit_history && req.edit_history.length > 0) {
                    editHistorySection.style.display = 'block';
                    
                    let historyHTML = '';
                    // Reverse to show most recent first
                    const reversedHistory = [...req.edit_history].reverse();
                    
                    reversedHistory.forEach((edit, index) => {
                        const editNumber = req.edit_history.length - index; // Show edit numbers correctly
                        const editDate = new Date(edit.edited_at).toLocaleString();
                        
                        historyHTML += `
                            <div class="edit-history-item" style="border: 1px solid #ddd; border-radius: 8px; padding: 15px; margin-bottom: 10px; background: #f9f9f9;">
                                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                                    <strong style="color: #333;">Edit #${editNumber}</strong>
                                    <small style="color: #666;">${editDate}</small>
                                </div>
                                <div style="margin-bottom: 8px;">
                                    <strong>Edited by:</strong> ${edit.edited_by.name}
                                </div>
                                <div style="margin-bottom: 8px;">
                                    <strong>Notes:</strong> ${edit.manager_notes || 'No notes provided'}
                                </div>
                                ${edit.changes && edit.changes.length > 0 ? `
                                <div style="margin-bottom: 8px;">
                                    <strong>Changes:</strong>
                                    <ul style="margin: 5px 0; padding-left: 20px;">
                                        ${edit.changes.map(change => `
                                            <li>${change.item_name}: 
                                                ${change.old_quantity} → ${change.new_quantity} units, 
                                                $${change.old_unit_cost} → $${change.new_unit_cost}/unit
                                                ($${parseFloat(change.old_total).toFixed(2)} → $${parseFloat(change.new_total).toFixed(2)})
                                            </li>
                                        `).join('')}
                                    </ul>
                                </div>
                                ` : '<div><strong>Changes:</strong> No quantity/cost changes</div>'}
                                <div>
                                    <strong>Total Cost:</strong> $${parseFloat(edit.old_total).toFixed(2)} → $${parseFloat(edit.new_total).toFixed(2)}
                                </div>
                            </div>
                        `;
                    });
                    
                    editHistoryContent.innerHTML = historyHTML;
                } else {
                    editHistorySection.style.display = 'none';
                }
                
                // Populate items grouped by supplier
                populateItems(req.suppliers, false);
                
                // Display overall total
                document.getElementById('detail-total-cost').textContent = `$${parseFloat(req.total_cost).toFixed(2)}`;
                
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

function populateItems(suppliers, isEditMode = false) {
    const itemsContainer = document.getElementById('detail-items');
    itemsContainer.innerHTML = '';
    
    let overallTotal = 0;
    
    // Loop through each supplier
    suppliers.forEach((supplier, supplierIndex) => {
        const supplierTotal = supplier.subtotal;
        overallTotal += supplierTotal;
        
        // Create supplier section
        const supplierSection = document.createElement('div');
        supplierSection.className = 'supplier-section';
        supplierSection.style.marginBottom = '20px';
        supplierSection.style.border = '1px solid #000000ff';
        supplierSection.style.borderRadius = '8px';
        supplierSection.style.overflow = 'hidden';
        
        // Supplier header
        const supplierHeader = document.createElement('div');
        supplierHeader.className = 'supplier-header';
        supplierHeader.style.background = '#f8fafc';
        supplierHeader.style.padding = '12px 16px';
        supplierHeader.style.borderBottom = '1px solid #000000ff';
        supplierHeader.style.fontWeight = 'bold';
        supplierHeader.style.display = 'flex';
        supplierHeader.style.justifyContent = 'space-between';
        supplierHeader.style.alignItems = 'center';
        supplierHeader.innerHTML = `
            <span style="color: #000000ff;">Supplier: ${supplier.supplier_name}</span>
            <span style="color: #059669;">Subtotal: $${parseFloat(supplierTotal).toFixed(2)}</span>
        `;
        supplierSection.appendChild(supplierHeader);
        
        // Items table for this supplier
        const itemsTable = document.createElement('div');
        
        // Header row
        const headerRow = document.createElement('div');
        headerRow.className = 'summary-item-row header';
        headerRow.style.display = 'grid';
        headerRow.style.gridTemplateColumns = isEditMode ? '2fr 1fr 1fr 1fr 1fr 1fr 1fr' : '2fr 1fr 1fr 1fr 1fr 1fr 1fr';
        headerRow.style.fontWeight = 'bold';
        headerRow.style.padding = '12px 16px';
        headerRow.style.borderBottom = '1px solid #e5e7eb';
        headerRow.style.background = '#f1f5f9';
        
        let headerHTML = `
            <div>Item Name</div>
            <div>Category</div>
            <div>Quantity</div>
            <div>Unit Cost</div>
            <div>Total</div>
            <div>Stock On Hand</div>
            <div>Notes</div>
        `;
        if (isEditMode) {
            headerHTML += '<div>Actions</div>';
        }
        headerRow.innerHTML = headerHTML;
        itemsTable.appendChild(headerRow);
        
        // Add items for this supplier
        supplier.items.forEach((item, itemIndex) => {
            const itemRow = document.createElement('div');
            itemRow.className = 'summary-item-row';
            itemRow.style.display = 'grid';
            itemRow.style.gridTemplateColumns = isEditMode ? '2fr 1fr 1fr 1fr 1fr 1fr 1fr 1fr' : '2fr 1fr 1fr 1fr 1fr 1fr 1fr';
            itemRow.style.padding = '12px 16px';
            itemRow.style.borderBottom = '1px solid #f1f5f9';
            itemRow.style.alignItems = 'center';
            
            const stockOnHand = item.stock_on_hand || 0;
            const stockClass = stockOnHand < item.quantity ? 'stock-info low-stock' : 'stock-info';
            
            let itemHTML = `
                <div>${item.item_name}</div>
                <div>${item.category}</div>
            `;
            
            if (isEditMode) {
                itemHTML += `
                    <div>
                        <input type="number" class="edit-input quantity-input" 
                               value="${item.quantity}" min="1" 
                               data-supplier-index="${supplierIndex}" 
                               data-item-index="${itemIndex}">
                    </div>
                    <div>
                        <input type="number" class="edit-input cost-input" 
                               value="${item.unit_cost}" min="0" step="0.01"
                               data-supplier-index="${supplierIndex}" 
                               data-item-index="${itemIndex}">
                    </div>
                `;
            } else {
                itemHTML += `
                    <div>${item.quantity} ${item.unit}</div>
                    <div>$${parseFloat(item.unit_cost).toFixed(2)}</div>
                `;
            }
            
            itemHTML += `
                <div>$${parseFloat(item.item_total).toFixed(2)}</div>
                <div class="${stockClass}">${stockOnHand}</div>
                <div style="font-size: 0.9rem; color: #6b7280;">${item.remarks || 'N/A'}</div>
            `;
            
            if (isEditMode) {
                itemHTML += `
                    <div>
                        <button class="edit-btn cancel" onclick="resetItem(${supplierIndex}, ${itemIndex})">
                            <i class="fas fa-undo"></i>
                        </button>
                    </div>
                `;
            }
            
            itemRow.innerHTML = itemHTML;
            itemsTable.appendChild(itemRow);
            
            // Add event listeners for edit inputs
            if (isEditMode) {
                const quantityInput = itemRow.querySelector('.quantity-input');
                const costInput = itemRow.querySelector('.cost-input');
                
                quantityInput.addEventListener('input', updateItemTotal);
                costInput.addEventListener('input', updateItemTotal);
            }
        });
        
        supplierSection.appendChild(itemsTable);
        itemsContainer.appendChild(supplierSection);
        
        // Add spacing between suppliers (except last one)
        if (supplierIndex < suppliers.length - 1) {
            const spacer = document.createElement('div');
            spacer.style.height = '16px';
            itemsContainer.appendChild(spacer);
        }
    });
    
    // Update overall total
    document.getElementById('detail-total-cost').textContent = `$${parseFloat(overallTotal).toFixed(2)}`;
}

function enableEditMode(suppliers) {
    console.log('Entering edit mode...'); // Debug log
    
    // Populate items in edit mode (with input fields)
    populateItems(suppliers, true);
    
    // Show manager notes section
    const managerNotesSection = document.getElementById('managerNotesSection');
    if (managerNotesSection) {
        managerNotesSection.style.display = 'block';
    }
    
    // Add save/cancel buttons if not already present
    const itemsContainer = document.getElementById('detail-items');
    const existingActions = itemsContainer.querySelector('.edit-actions');
    
    if (!existingActions) {
        const editActions = document.createElement('div');
        editActions.className = 'edit-actions';
        editActions.innerHTML = `
            <button class="edit-btn cancel" onclick="cancelEditMode()">Cancel</button>
            <button class="edit-btn save" onclick="saveChanges()">Save Changes</button>
        `;
        itemsContainer.appendChild(editActions);
    }
    
    // Hide edit button
    document.getElementById('editItemsBtn').style.display = 'none';
    
    console.log('Edit mode enabled'); // Debug log
}

function cancelEditMode() {
    if (originalItemsData) {
        populateItems(originalItemsData, false);
        document.getElementById('editItemsBtn').style.display = 'block';
        // Hide manager notes section and clear notes
        document.getElementById('managerNotesSection').style.display = 'none';
        document.getElementById('manager_notes').value = '';
    }
}

function resetItem(supplierIndex, itemIndex) {
    if (originalItemsData && originalItemsData[supplierIndex] && originalItemsData[supplierIndex].items[itemIndex]) {
        const originalItem = originalItemsData[supplierIndex].items[itemIndex];
        const quantityInput = document.querySelector(`.quantity-input[data-supplier-index="${supplierIndex}"][data-item-index="${itemIndex}"]`);
        const costInput = document.querySelector(`.cost-input[data-supplier-index="${supplierIndex}"][data-item-index="${itemIndex}"]`);
        
        if (quantityInput) quantityInput.value = originalItem.quantity;
        if (costInput) costInput.value = originalItem.unit_cost;
        
        updateItemTotal({ target: quantityInput });
    }
}

function updateItemTotal(event) {
    const input = event.target;
    const supplierIndex = input.getAttribute('data-supplier-index');
    const itemIndex = input.getAttribute('data-item-index');
    
    const quantityInput = document.querySelector(`.quantity-input[data-supplier-index="${supplierIndex}"][data-item-index="${itemIndex}"]`);
    const costInput = document.querySelector(`.cost-input[data-supplier-index="${supplierIndex}"][data-item-index="${itemIndex}"]`);
    
    if (quantityInput && costInput) {
        const quantity = parseFloat(quantityInput.value) || 0;
        const unitCost = parseFloat(costInput.value) || 0;
        const total = quantity * unitCost;
        
        // Find the total cell and update it
        const itemRow = input.closest('.summary-item-row');
        const totalCell = itemRow.querySelector('div:nth-child(5)');
        if (totalCell) {
            totalCell.textContent = `$${total.toFixed(2)}`;
        }
        
        // Update supplier subtotal and overall total
        updateTotals();
    }
}

function updateTotals() {
    let overallTotal = 0;
    
    document.querySelectorAll('.supplier-section').forEach(supplierSection => {
        let supplierTotal = 0;
        const itemRows = supplierSection.querySelectorAll('.summary-item-row:not(.header)');
        
        itemRows.forEach(row => {
            const totalCell = row.querySelector('div:nth-child(5)');
            if (totalCell) {
                const totalText = totalCell.textContent.replace('$', '');
                supplierTotal += parseFloat(totalText) || 0;
            }
        });
        
        // Update supplier subtotal
        const subtotalSpan = supplierSection.querySelector('.supplier-header span:last-child');
        if (subtotalSpan) {
            subtotalSpan.textContent = `Subtotal: $${supplierTotal.toFixed(2)}`;
        }
        
        overallTotal += supplierTotal;
    });
    
    // Update overall total
    document.getElementById('detail-total-cost').textContent = `$${overallTotal.toFixed(2)}`;
}

function saveChanges() {
    const managerNotes = document.getElementById('manager_notes').value.trim();
    
    // Validate manager notes
    if (!managerNotes) {
        alert('Please provide a reason for editing these items in the Manager Edit Notes field.');
        document.getElementById('manager_notes').focus();
        return;
    }
    
    const updatedSuppliers = [];
    
    document.querySelectorAll('.supplier-section').forEach((supplierSection, supplierIndex) => {
        const supplierHeader = supplierSection.querySelector('.supplier-header span:first-child');
        const supplierName = supplierHeader.textContent.replace('Supplier: ', '');
        
        const items = [];
        const itemRows = supplierSection.querySelectorAll('.summary-item-row:not(.header)');
        
        itemRows.forEach((row, itemIndex) => {
            const itemName = row.querySelector('div:nth-child(1)').textContent;
            const category = row.querySelector('div:nth-child(2)').textContent;
            const quantityInput = row.querySelector('.quantity-input');
            const costInput = row.querySelector('.cost-input');
            const stockOnHand = parseInt(row.querySelector('div:nth-child(6)').textContent) || 0;
            const remarks = row.querySelector('div:nth-child(7)').textContent;
            
            const quantity = quantityInput ? parseFloat(quantityInput.value) : 0;
            const unitCost = costInput ? parseFloat(costInput.value) : 0;
            const itemTotal = quantity * unitCost;
            
            items.push({
                item_name: itemName,
                category: category,
                quantity: quantity,
                unit_cost: unitCost,
                item_total: itemTotal,
                stock_on_hand: stockOnHand,
                remarks: remarks,
                unit: 'pcs'
            });
        });
        
        const subtotalSpan = supplierSection.querySelector('.supplier-header span:last-child');
        const subtotal = parseFloat(subtotalSpan.textContent.replace('Subtotal: $', '')) || 0;
        
        updatedSuppliers.push({
            supplier_name: supplierName,
            items: items,
            subtotal: subtotal
        });
    });
    
    // Send updated data to server with manager notes
    fetch(`/dashboard/manager/requisition/update/${currentRequisitionId}/`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify({
            suppliers: updatedSuppliers,
            manager_notes: managerNotes  // Include manager notes
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            alert('Requisition updated successfully!');
            // Hide manager notes section and clear notes
            document.getElementById('managerNotesSection').style.display = 'none';
            document.getElementById('manager_notes').value = '';
            // Refresh the details view
            showRequisitionDetails(currentRequisitionId);
        } else {
            alert('Error updating requisition: ' + (data.message || 'Unknown error'));
        }
    })
    .catch(error => {
        console.error('Error updating requisition:', error);
        alert('Error updating requisition. Please try again.');
    });
}

function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

function resetEditMode() {
    currentRequisitionId = null;
    originalItemsData = null;
    document.getElementById('editItemsBtn').style.display = 'none';
    // Hide and clear manager notes
    document.getElementById('managerNotesSection').style.display = 'none';
    document.getElementById('manager_notes').value = '';
    // Hide edit history section
    document.getElementById('editHistorySection').style.display = 'none';
    // Reset auto-edit flag
    window.autoEnterEditMode = false;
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