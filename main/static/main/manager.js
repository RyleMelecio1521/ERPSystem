// Manager Dashboard JavaScript
document.addEventListener('DOMContentLoaded', function() {
    // Initialize global flags
    window.autoEnterEditMode = false;
    
    // View Requisition Modal functionality
    const viewModal = document.getElementById('viewRequisitionModal');
    const deleteModal = document.getElementById('deleteRequisitionModal');
    
    if (!viewModal || !deleteModal) {
        console.error('Modals not found!');
        return;
    }
    
    // Close buttons
    const viewCloseBtn = viewModal.querySelector('.close');
    const deleteCloseBtn = deleteModal.querySelector('.close');
    const cancelDeleteBtn = document.getElementById('cancelDelete');
    
    if (viewCloseBtn) {
        viewCloseBtn.addEventListener('click', function() {
            viewModal.style.display = 'none';
            resetEditMode();
        });
    }
    
    if (deleteCloseBtn) {
        deleteCloseBtn.addEventListener('click', function() {
            deleteModal.style.display = 'none';
            resetDeleteForm();
        });
    }
    
    if (cancelDeleteBtn) {
        cancelDeleteBtn.addEventListener('click', function() {
            deleteModal.style.display = 'none';
            resetDeleteForm();
        });
    }
    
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
            if (requisitionId) {
                window.autoEnterEditMode = false;
                showRequisitionDetails(requisitionId);
            }
        });
    });
    
    // Edit requisition items - from table
    document.querySelectorAll('.edit-btn').forEach(function(btn) {
        btn.addEventListener('click', function(e) {
            e.preventDefault();
            e.stopPropagation();
            const requisitionId = this.getAttribute('data-requisition-id');
            if (requisitionId) {
                window.autoEnterEditMode = true;
                showRequisitionDetails(requisitionId);
            }
        });
    });
        
    // Delete requisition - open modal
    document.querySelectorAll('.delete-btn').forEach(function(btn) {
        btn.addEventListener('click', function() {
            const requisitionId = this.getAttribute('data-requisition-id');
            if (requisitionId) {
                openDeleteModal(requisitionId);
            }
        });
    });
    
    // Handle delete form submission
    const deleteForm = document.getElementById('deleteRequisitionForm');
    if (deleteForm) {
        deleteForm.addEventListener('submit', function(e) {
            const deletionReason = document.getElementById('deletion_reason');
            if (deletionReason && !deletionReason.value.trim()) {
                e.preventDefault();
                alert('Please provide a reason for deletion.');
                return false;
            }
            return true;
        });
    }
});

// Global variables
let currentRequisitionId = null;
let originalItemsData = null;
let currentSuppliersData = null;

function showRequisitionDetails(requisitionId) {
    if (!requisitionId) {
        console.error('No requisition ID provided');
        return;
    }
    
    currentRequisitionId = requisitionId;
    
    const modal = document.getElementById('viewRequisitionModal');
    if (!modal) {
        console.error('Modal not found!');
        return;
    }
    
    // Show loading state
    modal.style.display = 'block';
    
    // Fetch requisition details
    fetch(`/dashboard/manager/requisition/details/${requisitionId}/`)
        .then(res => {
            if (!res.ok) throw new Error(`HTTP error! status: ${res.status}`);
            return res.json();
        })
        .then(data => {
            if (!data.success) {
                throw new Error(data.message || 'Failed to load requisition details');
            }
            
            const req = data.requisition;
            
            // Store data
            originalItemsData = req.suppliers ? JSON.parse(JSON.stringify(req.suppliers)) : [];
            currentSuppliersData = req.suppliers;
            
            // Populate header info
            const setTextContent = (elementId, value) => {
                const element = document.getElementById(elementId);
                if (element) element.textContent = value || 'N/A';
            };
            
            setTextContent('detail-requester', `${req.requested_by.first_name} ${req.requested_by.last_name}`);
            setTextContent('detail-date-requested', req.created_at);
            setTextContent('detail-priority', req.priority_level);
            setTextContent('detail-title', req.title);
            setTextContent('detail-date-needed', req.needed_by);
            setTextContent('detail-type', req.type);
            
            // Status
            const statusElement = document.getElementById('detail-status');
            if (statusElement) {
                statusElement.textContent = req.status;
                statusElement.className = `status ${req.status.toLowerCase()}`;
            }
            
            // Edit button
            const editBtn = document.getElementById('editItemsBtn');
            if (editBtn) {
                if (req.status === 'Pending' || req.status === 'Edited') {
                    editBtn.style.display = 'inline-block';
                    editBtn.onclick = () => enableEditMode(currentSuppliersData);
                } else {
                    editBtn.style.display = 'none';
                }
            }
            
            // Edit History Section
            const editHistorySection = document.getElementById('editHistorySection');
            const editHistoryContent = document.getElementById('editHistoryContent');
            
            if (req.edit_history && req.edit_history.length > 0) {
                editHistorySection.style.display = 'block';
                let historyHTML = '';
                const reversedHistory = [...req.edit_history].reverse();
                
                reversedHistory.forEach((edit, index) => {
                    const editNumber = req.edit_history.length - index;
                    const editDate = new Date(edit.edited_at).toLocaleString();
                    
                    historyHTML += `
                        <div class="edit-history-item">
                            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                                <strong>Edit #${editNumber}</strong>
                                <small>${editDate}</small>
                            </div>
                            <div style="margin-bottom: 8px;">
                                <strong>Edited by:</strong> ${edit.edited_by?.name || 'Unknown'}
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
                                                $${parseFloat(change.old_unit_cost || 0).toFixed(2)} → $${parseFloat(change.new_unit_cost || 0).toFixed(2)}/unit
                                                ($${parseFloat(change.old_total || 0).toFixed(2)} → $${parseFloat(change.new_total || 0).toFixed(2)})
                                            </li>
                                        `).join('')}
                                    </ul>
                                </div>
                            ` : '<div><strong>Changes:</strong> No quantity/cost changes</div>'}
                            <div>
                                <strong>Total Cost:</strong> $${parseFloat(edit.old_total || 0).toFixed(2)} → $${parseFloat(edit.new_total || 0).toFixed(2)}
                            </div>
                        </div>
                    `;
                });
                
                editHistoryContent.innerHTML = historyHTML;
            } else {
                editHistorySection.style.display = 'none';
            }
            
            // Populate items
            if (req.suppliers && req.suppliers.length > 0) {
                if (window.autoEnterEditMode === true && (req.status === 'Pending' || req.status === 'Edited')) {
                    enableEditMode(req.suppliers);
                } else {
                    populateItems(req.suppliers, false);
                }
                window.autoEnterEditMode = false;
            } else {
                const itemsContainer = document.getElementById('detail-items');
                if (itemsContainer) {
                    itemsContainer.innerHTML = '<div class="empty">No items found in this requisition.</div>';
                }
            }
            
            // Total cost
            setTextContent('detail-total-cost', `$${parseFloat(req.total_cost || 0).toFixed(2)}`);
            
        })
        .catch(err => {
            console.error('Error fetching details:', err);
            alert('Error loading requisition details: ' + err.message);
            modal.style.display = 'none';
            window.autoEnterEditMode = false;
        });
}

function populateItems(suppliers, isEditMode = false) {
    const itemsContainer = document.getElementById('detail-items');
    if (!itemsContainer) {
        console.error('detail-items container not found!');
        return;
    }
    
    itemsContainer.innerHTML = '';
    
    if (!suppliers || suppliers.length === 0) {
        itemsContainer.innerHTML = '<div class="empty">No items found.</div>';
        return;
    }
    
    let overallTotal = 0;
    
    suppliers.forEach((supplier, supplierIndex) => {
        const supplierTotal = parseFloat(supplier.subtotal || 0);
        overallTotal += supplierTotal;
        
        // Create supplier section
        const supplierSection = document.createElement('div');
        supplierSection.className = 'supplier-section';
        
        // Supplier header
        const supplierHeader = document.createElement('div');
        supplierHeader.className = 'supplier-header';
        supplierHeader.innerHTML = `
            <span>Supplier: ${supplier.supplier_name || 'Unknown'}</span>
            <span>Subtotal: $${parseFloat(supplierTotal).toFixed(2)}</span>
        `;
        supplierSection.appendChild(supplierHeader);
        
        // Items table
        const itemsTable = document.createElement('div');
        
        // Header row
        const headerRow = document.createElement('div');
        headerRow.className = 'summary-item-row header';
        headerRow.style.display = 'grid';
        headerRow.style.gridTemplateColumns = isEditMode ? '2fr 1fr 1fr 1fr 1fr 1fr 1fr 0.5fr' : '2fr 1fr 1fr 1fr 1fr 1fr 1fr';
        headerRow.innerHTML = `
            <div>Item Name</div>
            <div>Category</div>
            <div>Quantity</div>
            <div>Unit Cost</div>
            <div>Total</div>
            <div>Stock On Hand</div>
            <div>Notes</div>
            ${isEditMode ? '<div>Reset</div>' : ''}
        `;
        itemsTable.appendChild(headerRow);
        
        // Items
        supplier.items.forEach((item, itemIndex) => {
            const itemRow = document.createElement('div');
            itemRow.className = 'summary-item-row';
            itemRow.style.display = 'grid';
            itemRow.style.gridTemplateColumns = isEditMode ? '2fr 1fr 1fr 1fr 1fr 1fr 1fr 0.5fr' : '2fr 1fr 1fr 1fr 1fr 1fr 1fr';
            
            const stockOnHand = item.stock_on_hand || 0;
            const quantity = item.quantity || 0;
            const unitCost = parseFloat(item.unit_cost || 0);
            const itemTotal = parseFloat(item.item_total || (quantity * unitCost));
            const stockClass = stockOnHand < quantity ? 'stock-info low-stock' : 'stock-info';
            
            let itemHTML = `
                <div>${item.item_name || 'N/A'}</div>
                <div>${item.category || item.item_category || 'N/A'}</div>
            `;
            
            if (isEditMode) {
                itemHTML += `
                    <div><input type="number" class="edit-input quantity-input" 
                           value="${quantity}" min="1" 
                           data-supplier-index="${supplierIndex}" 
                           data-item-index="${itemIndex}"></div>
                    <div><input type="number" class="edit-input cost-input" 
                           value="${unitCost}" min="0" step="0.01"
                           data-supplier-index="${supplierIndex}" 
                           data-item-index="${itemIndex}"></div>
                `;
            } else {
                itemHTML += `
                    <div>${quantity} ${item.unit || 'pcs'}</div>
                    <div>$${unitCost.toFixed(2)}</div>
                `;
            }
            
            itemHTML += `
                <div class="item-total">$${itemTotal.toFixed(2)}</div>
                <div class="${stockClass}">${stockOnHand}</div>
                <div>${item.remarks || item.notes || 'N/A'}</div>
            `;
            
            if (isEditMode) {
                itemHTML += `
                    <div>
                        <button class="btn-icon reset-btn" onclick="resetItem(${supplierIndex}, ${itemIndex})" title="Reset to original">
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
                
                if (quantityInput) quantityInput.addEventListener('input', updateItemTotal);
                if (costInput) costInput.addEventListener('input', updateItemTotal);
            }
        });
        
        supplierSection.appendChild(itemsTable);
        itemsContainer.appendChild(supplierSection);
    });
    
    // Add edit actions if in edit mode
    if (isEditMode) {
        const editActions = document.createElement('div');
        editActions.className = 'edit-actions';
        editActions.innerHTML = `
            <button class="btn btn-secondary" onclick="cancelEditMode()">Cancel</button>
            <button class="btn btn-primary" onclick="saveChanges()">Save Changes</button>
        `;
        itemsContainer.appendChild(editActions);
    }
    
    // Update overall total
    const totalCostElement = document.getElementById('detail-total-cost');
    if (totalCostElement) {
        totalCostElement.textContent = `$${parseFloat(overallTotal).toFixed(2)}`;
    }
}

function enableEditMode(suppliers) {
    if (!suppliers || suppliers.length === 0) {
        if (currentSuppliersData) {
            suppliers = currentSuppliersData;
        } else {
            alert('No items data available for editing.');
            return;
        }
    }
    
    populateItems(suppliers, true);
    
    // Show manager notes section
    const managerNotesSection = document.getElementById('managerNotesSection');
    if (managerNotesSection) {
        managerNotesSection.style.display = 'block';
    }
    
    // Hide edit button
    const editBtn = document.getElementById('editItemsBtn');
    if (editBtn) {
        editBtn.style.display = 'none';
    }
}

function cancelEditMode() {
    if (originalItemsData) {
        populateItems(originalItemsData, false);
        const editBtn = document.getElementById('editItemsBtn');
        if (editBtn) {
            editBtn.style.display = 'block';
        }
        
        const managerNotesSection = document.getElementById('managerNotesSection');
        if (managerNotesSection) {
            managerNotesSection.style.display = 'none';
        }
        
        const managerNotes = document.getElementById('manager_notes');
        if (managerNotes) {
            managerNotes.value = '';
        }
    }
}

function resetItem(supplierIndex, itemIndex) {
    if (originalItemsData && originalItemsData[supplierIndex] && originalItemsData[supplierIndex].items[itemIndex]) {
        const originalItem = originalItemsData[supplierIndex].items[itemIndex];
        const quantityInput = document.querySelector(`.quantity-input[data-supplier-index="${supplierIndex}"][data-item-index="${itemIndex}"]`);
        const costInput = document.querySelector(`.cost-input[data-supplier-index="${supplierIndex}"][data-item-index="${itemIndex}"]`);
        
        if (quantityInput) quantityInput.value = originalItem.quantity || 0;
        if (costInput) costInput.value = originalItem.unit_cost || 0;
        
        updateItemTotal({ target: quantityInput || costInput });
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
        
        // Update item total
        const itemRow = input.closest('.summary-item-row');
        if (itemRow) {
            const totalCell = itemRow.querySelector('.item-total');
            if (totalCell) {
                totalCell.textContent = `$${total.toFixed(2)}`;
            }
        }
        
        updateTotals();
    }
}

function updateTotals() {
    let overallTotal = 0;
    
    document.querySelectorAll('.supplier-section').forEach(supplierSection => {
        let supplierTotal = 0;
        const itemRows = supplierSection.querySelectorAll('.summary-item-row:not(.header)');
        
        itemRows.forEach(row => {
            const totalCell = row.querySelector('.item-total');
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
    const totalCostElement = document.getElementById('detail-total-cost');
    if (totalCostElement) {
        totalCostElement.textContent = `$${overallTotal.toFixed(2)}`;
    }
}

function saveChanges() {
    const managerNotesInput = document.getElementById('manager_notes');
    const managerNotes = managerNotesInput ? managerNotesInput.value.trim() : '';
    
    if (!managerNotes) {
        alert('Please provide a reason for editing these items.');
        if (managerNotesInput) managerNotesInput.focus();
        return;
    }
    
    if (!currentRequisitionId) {
        alert('No requisition selected.');
        return;
    }
    
    const updatedSuppliers = [];
    
    document.querySelectorAll('.supplier-section').forEach(supplierSection => {
        const supplierHeader = supplierSection.querySelector('.supplier-header span:first-child');
        if (!supplierHeader) return;
        
        const supplierName = supplierHeader.textContent.replace('Supplier: ', '');
        const items = [];
        
        supplierSection.querySelectorAll('.summary-item-row:not(.header)').forEach(row => {
            const itemNameCell = row.querySelector('div:nth-child(1)');
            const categoryCell = row.querySelector('div:nth-child(2)');
            const quantityInput = row.querySelector('.quantity-input');
            const costInput = row.querySelector('.cost-input');
            const stockOnHandCell = row.querySelector('div:nth-child(6)');
            const remarksCell = row.querySelector('div:nth-child(7)');
            
            if (!itemNameCell) return;
            
            items.push({
                item_name: itemNameCell.textContent || '',
                category: categoryCell ? categoryCell.textContent : '',
                quantity: quantityInput ? parseFloat(quantityInput.value) || 0 : 0,
                unit_cost: costInput ? parseFloat(costInput.value) || 0 : 0,
                item_total: (quantityInput ? parseFloat(quantityInput.value) || 0 : 0) * (costInput ? parseFloat(costInput.value) || 0 : 0),
                stock_on_hand: stockOnHandCell ? parseInt(stockOnHandCell.textContent) || 0 : 0,
                remarks: remarksCell ? remarksCell.textContent : '',
                unit: 'pcs'
            });
        });
        
        const subtotalSpan = supplierSection.querySelector('.supplier-header span:last-child');
        const subtotalText = subtotalSpan ? subtotalSpan.textContent.replace('Subtotal: $', '') : '0';
        
        updatedSuppliers.push({
            supplier_name: supplierName,
            items: items,
            subtotal: parseFloat(subtotalText) || 0
        });
    });
    
    const postData = {
        suppliers: updatedSuppliers,
        manager_notes: managerNotes
    };
    
    fetch(`/dashboard/manager/requisition/update/${currentRequisitionId}/`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify(postData)
    })
    .then(response => {
        if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
        return response.json();
    })
    .then(data => {
        if (data.success) {
            alert('Requisition updated successfully!');
            
            const managerNotesSection = document.getElementById('managerNotesSection');
            if (managerNotesSection) managerNotesSection.style.display = 'none';
            
            if (managerNotesInput) managerNotesInput.value = '';
            
            showRequisitionDetails(currentRequisitionId);
        } else {
            alert('Error: ' + (data.message || 'Unknown error'));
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
    currentSuppliersData = null;
    window.autoEnterEditMode = false;
    
    const editBtn = document.getElementById('editItemsBtn');
    if (editBtn) editBtn.style.display = 'none';
    
    const managerNotesSection = document.getElementById('managerNotesSection');
    if (managerNotesSection) managerNotesSection.style.display = 'none';
    
    const managerNotes = document.getElementById('manager_notes');
    if (managerNotes) managerNotes.value = '';
    
    const editHistorySection = document.getElementById('editHistorySection');
    if (editHistorySection) editHistorySection.style.display = 'none';
}

function openDeleteModal(requisitionId) {
    const modal = document.getElementById('deleteRequisitionModal');
    const form = document.getElementById('deleteRequisitionForm');
    const reqIdSpan = document.getElementById('deleteReqId');
    
    if (!modal || !form || !reqIdSpan) {
        console.error('Delete modal elements not found');
        return;
    }
    
    reqIdSpan.textContent = '#' + requisitionId;
    form.action = `/dashboard/manager/requisition/delete/${requisitionId}/`;
    modal.style.display = 'block';
    
    setTimeout(() => {
        const deletionReason = document.getElementById('deletion_reason');
        if (deletionReason) deletionReason.focus();
    }, 100);
}

function resetDeleteForm() {
    const deletionReason = document.getElementById('deletion_reason');
    if (deletionReason) deletionReason.value = '';
}