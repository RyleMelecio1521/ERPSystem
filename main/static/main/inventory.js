// ===== RECEIVING INSPECTION FUNCTIONS =====
// These must be at the top level so they're globally available

let currentReceivingItems = [];
let returnItems = [];

function openReceivingForm(poId) {
    console.log('Opening receiving form for PO:', poId);
    
    // Fetch PO details and items via API
    fetch(`/api/po-details/${poId}/`)
        .then(response => {
            console.log('API Response status:', response.status);
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            return response.json();
        })
        .then(poData => {
            document.getElementById('receivingPOId').value = poId;
            document.getElementById('receivingPONumber').textContent = poId;
            document.getElementById('receivingSupplierName').textContent = poData.supplier.name;
            
            // Set delivery date and DR number if available
            if (poData.delivery_receipts && poData.delivery_receipts.length > 0) {
                const dr = poData.delivery_receipts[0];
                document.getElementById('receivingDeliveryDate').textContent = dr.delivery_date ? new Date(dr.delivery_date).toLocaleDateString() : 'N/A';
                document.getElementById('receivingDRNumber').textContent = dr.dr_number || 'N/A';
                
                // Show and setup DR button
                const viewDRButton = document.getElementById('viewDRButton');
                viewDRButton.style.display = 'inline-block';
                viewDRButton.onclick = function() { openDRViewer(poId); };
            } else {
                document.getElementById('receivingDeliveryDate').textContent = 'N/A';
                document.getElementById('receivingDRNumber').textContent = 'N/A';
                document.getElementById('viewDRButton').style.display = 'none';
            }
            
            // Setup PO view button
            document.getElementById('viewPOButton').href = `/dashboard/purchase-orders/pdf/${poId}/`;
            
            // Set form action
            const form = document.getElementById('receivingForm');
            form.action = `/dashboard/inventory/submit-receiving/${poId}/`;
            
            // Check if items exist
            if (!poData.items || poData.items.length === 0) {
                console.warn('No items found in PO data');
                document.getElementById('receivingItemsBody').innerHTML = `
                    <tr>
                        <td colspan="9" class="text-center">No items found in this purchase order</td>
                    </tr>
                `;
            } else {
                console.log('Populating items:', poData.items);
                // Populate items table with enhanced columns
                populateReceivingItems(poData);
            }
            
            document.getElementById('receivingModal').style.display = 'block';
        })
        .catch(error => {
            console.error('Error fetching PO details:', error);
            alert('Error loading PO details: ' + error.message);
        });
}

function populateReceivingItems(poData) {
    const tbody = document.getElementById('receivingItemsBody');
    tbody.innerHTML = '';
    currentReceivingItems = [];
    returnItems = [];
    
    console.log('Processing items:', poData.items);
    
    if (!poData.items || poData.items.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="9" class="text-center" style="padding: 20px; color: #666;">
                    <i class="fas fa-exclamation-triangle"></i> No items found in this purchase order
                </td>
            </tr>
        `;
        return;
    }
    
    poData.items.forEach((item, index) => {
        console.log('Processing item:', item);
        
        const row = document.createElement('tr');
        row.innerHTML = `
            <td>${item.item?.name || 'Unknown Item'}</td>
            <td>${item.quantity_ordered || 0}</td>
            <td>
                <input type="number" 
                       class="delivered-qty-input" 
                       value="${item.quantity_ordered || 0}" 
                       min="0" 
                       max="${(item.quantity_ordered || 0) * 2}"
                       onchange="updateQuantities(${index})"
                       id="deliveredQty_${index}"
                       title="Actual quantity received based on DR and physical count">
                <small style="display: block; color: #666; font-size: 11px; margin-top: 4px;">
                    Compare with DR
                </small>
            </td>
            <td>
                <input type="number" 
                       class="return-qty-input" 
                       value="0" 
                       min="0" 
                       max="${item.quantity_ordered || 0}"
                       onchange="updateQuantities(${index})"
                       id="returnQty_${index}"
                       title="Quantity you want to return">
            </td>
            <td id="acceptedQty_${index}">${item.quantity_ordered || 0}</td>
            <td>₱${item.unit_cost || '0.00'}</td>
            <td id="variance_${index}">0</td>
            <td>
                <input type="text" 
                       class="return-reason-input" 
                       placeholder="Reason for return..."
                       onchange="updateReturnReason(${index})"
                       id="returnReason_${index}"
                       style="width: 100%; padding: 4px; font-size: 12px;">
            </td>
            <td id="status_${index}">
                <span class="status item-good">Good</span>
            </td>
        `;
        tbody.appendChild(row);
        
        // Store the po_item_id for form submission with enhanced fields
        currentReceivingItems.push({
            po_item_id: item.po_item_id || index,
            item: item.item || { name: 'Unknown Item' },
            quantity_ordered: item.quantity_ordered || 0,
            unit_cost: item.unit_cost || 0,
            delivered_qty: item.quantity_ordered || 0,
            return_qty: 0,
            accepted_qty: item.quantity_ordered || 0,
            status: 'good',
            return_reason: '',
            notes: ''
        });
    });

    // Initialize variance for all items
    currentReceivingItems.forEach((item, index) => {
        updateVariance(index);
    });
    
    console.log('Current receiving items:', currentReceivingItems);
}

// ENHANCED: Update item status with partial returns and proper validation
function updateItemStatus(index) {
    const item = currentReceivingItems[index];
    const statusElement = document.getElementById(`status_${index}`);
    const returnReasonInput = document.getElementById(`returnReason_${index}`);
    
    // Enable/disable return reason based on return quantity
    if (item.return_qty > 0) {
        returnReasonInput.disabled = false;
        returnReasonInput.placeholder = "Reason for return...";
        returnReasonInput.required = true;
    } else {
        returnReasonInput.disabled = true;
        returnReasonInput.placeholder = "Enter return quantity first";
        returnReasonInput.required = false;
        returnReasonInput.value = ''; // Clear reason if no return
        item.return_reason = '';
    }
    
    // Determine status based on quantities (using short status codes)
    if (item.return_qty > 0 && item.return_qty < item.delivered_qty) {
        statusElement.innerHTML = '<span class="status item-partial">Partial Return</span>';
        item.status = 'partial'; // 7 chars
    } else if (item.return_qty === item.delivered_qty && item.delivered_qty > 0) {
        statusElement.innerHTML = '<span class="status item-returned">Fully Returned</span>';
        item.status = 'returned'; // 8 chars
    } else if (item.delivered_qty === item.quantity_ordered && item.return_qty === 0) {
        statusElement.innerHTML = '<span class="status item-good">Good</span>';
        item.status = 'good'; // 4 chars
    } else if (item.delivered_qty > item.quantity_ordered) {
        statusElement.innerHTML = '<span class="status item-over">Over Delivered</span>';
        item.status = 'over'; // 4 chars
    } else if (item.delivered_qty < item.quantity_ordered && item.delivered_qty > 0) {
        statusElement.innerHTML = '<span class="status item-under">Under Delivered</span>';
        item.status = 'under'; // 5 chars
    } else if (item.delivered_qty === 0) {
        statusElement.innerHTML = '<span class="status item-missing">Missing</span>';
        item.status = 'missing'; // 7 chars
    } else {
        statusElement.innerHTML = '<span class="status">Not Inspected</span>';
        item.status = 'pending'; // 7 chars
    }
    
    console.log(`Item ${index} status: ${item.status} (${item.status.length} chars)`);
}

// NEW: Validate return reason when return quantity is entered
function validateReturnReason(index) {
    const item = currentReceivingItems[index];
    const returnReasonInput = document.getElementById(`returnReason_${index}`);
    
    if (item.return_qty > 0 && (!item.return_reason || item.return_reason.trim() === '')) {
        returnReasonInput.style.borderColor = '#dc3545';
        returnReasonInput.title = 'Return reason is required when returning items';
        return false;
    } else {
        returnReasonInput.style.borderColor = '';
        returnReasonInput.title = '';
        return true;
    }
}

// ENHANCED: Update quantities with validation
function updateQuantities(index) {
    const deliveredQty = parseInt(document.getElementById(`deliveredQty_${index}`).value) || 0;
    const returnQty = parseInt(document.getElementById(`returnQty_${index}`).value) || 0;
    const orderedQty = currentReceivingItems[index].quantity_ordered;
    
    // Validate return quantity doesn't exceed delivered quantity
    if (returnQty > deliveredQty) {
        alert('Return quantity cannot exceed delivered quantity!');
        document.getElementById(`returnQty_${index}`).value = 0;
        return;
    }
    
    // Calculate accepted quantity
    const acceptedQty = deliveredQty - returnQty;
    
    // Update displayed accepted quantity
    document.getElementById(`acceptedQty_${index}`).textContent = acceptedQty;
    
    // Update current items array
    currentReceivingItems[index].delivered_qty = deliveredQty;
    currentReceivingItems[index].return_qty = returnQty;
    currentReceivingItems[index].accepted_qty = acceptedQty;
    
    // Update status based on quantities
    updateItemStatus(index);
    
    // Validate return reason
    validateReturnReason(index);
    
    // Update variance
    updateVariance(index);
    
    // Update return slip section
    updateReturnSlip();
}

// ENHANCED: Update return reason with validation
function updateReturnReason(index) {
    const reason = document.getElementById(`returnReason_${index}`).value;
    currentReceivingItems[index].return_reason = reason;
    validateReturnReason(index);
    updateItemStatus(index);
    updateReturnSlip();
}

function updateVariance(index) {
    const deliveredQty = currentReceivingItems[index].delivered_qty;
    const orderedQty = currentReceivingItems[index].quantity_ordered;
    const variance = deliveredQty - orderedQty;
    
    const varianceElement = document.getElementById(`variance_${index}`);
    varianceElement.textContent = variance;
    varianceElement.className = '';
    
    if (variance > 0) {
        varianceElement.classList.add('variance-positive');
        varianceElement.textContent = `+${variance}`;
    } else if (variance < 0) {
        varianceElement.classList.add('variance-negative');
        varianceElement.textContent = variance;
    } else {
        varianceElement.classList.add('variance-neutral');
        varianceElement.textContent = variance;
    }
}

// KEEP OLD FUNCTIONS FOR BACKWARD COMPATIBILITY BUT MARK AS DEPRECATED
function markItemGood(index) {
    // Set return quantity to 0 and update status
    document.getElementById(`returnQty_${index}`).value = 0;
    updateQuantities(index);
}

function markItemReturn(index) {
    const item = currentReceivingItems[index];
    const deliveredQty = parseInt(document.getElementById(`deliveredQty_${index}`).value) || 0;
    
    if (deliveredQty === 0) {
        alert('Delivered quantity cannot be zero for return items.');
        return;
    }
    
    // Show return reason prompt
    const reason = prompt(`Enter return reason for ${item.item.name}:`, 'Damaged/Wrong item/Expired');
    if (reason === null) return;
    
    if (!reason.trim()) {
        alert('Return reason is required.');
        return;
    }
    
    // Set return quantity to delivered quantity and update reason
    document.getElementById(`returnQty_${index}`).value = deliveredQty;
    document.getElementById(`returnReason_${index}`).value = reason;
    updateQuantities(index);
}

// ENHANCED: Update return slip with proper status display
function updateReturnSlip() {
    const returnBody = document.getElementById('returnItemsBody');
    returnBody.innerHTML = '';
    
    // Filter items with returns
    returnItems = currentReceivingItems.filter(item => item.return_qty > 0);
    
    if (returnItems.length > 0) {
        document.getElementById('returnSlipSection').style.display = 'block';
        
        returnItems.forEach((item, index) => {
            let statusClass = 'item-returned';
            let statusText = 'Fully Returned';
            
            if (item.status === 'partial') {
                statusClass = 'item-partial';
                statusText = 'Partial Return';
            }
            
            const row = document.createElement('tr');
            row.innerHTML = `
                <td>${item.item.name}</td>
                <td>${item.quantity_ordered}</td>
                <td>${item.delivered_qty}</td>
                <td>${item.return_qty}</td>
                <td>${item.accepted_qty}</td>
                <td>${item.return_reason || 'No reason provided'}</td>
                <td>
                    <span class="status ${statusClass}">${statusText}</span>
                </td>
            `;
            returnBody.appendChild(row);
        });
    } else {
        document.getElementById('returnSlipSection').style.display = 'none';
    }
}

// KEEP: Remove from return function (for backward compatibility)
function removeFromReturn(index) {
    document.getElementById(`returnQty_${index}`).value = 0;
    document.getElementById(`returnReason_${index}`).value = '';
    updateQuantities(index);
}

// ENHANCED: Generate return slip function
function generateReturnSlip() {
    if (returnItems.length === 0) {
        alert('No items to return.');
        return;
    }
    
    // Show confirmation dialog
    const confirmGenerate = confirm(`Generate return slip for ${returnItems.length} item(s)? This will send the return slip to Super Admin for approval.`);
    
    if (confirmGenerate) {
        console.log('Generating return slip for items:', returnItems);
        
        // Update the UI to show return slip is being generated
        const returnSlipSection = document.getElementById('returnSlipSection');
        const submitBtn = document.getElementById('submitReceivingBtn');
        
        // Show loading state
        if (submitBtn) {
            submitBtn.disabled = true;
            submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Generating Return Slip...';
        }
        
        // Show success message and enable submission
        setTimeout(() => {
            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.innerHTML = '<i class="fas fa-paper-plane"></i> Submit Receiving Report with Return Slip';
            }
            
            // Update the return slip section to show it's ready
            const returnHeader = returnSlipSection.querySelector('.card-header h5');
            if (returnHeader) {
                returnHeader.innerHTML = '<i class="fas fa-check-circle" style="color: #28a745;"></i> Return Slip Ready';
            }
            
            // Add a success indicator
            const successIndicator = document.createElement('div');
            successIndicator.className = 'alert alert-success';
            successIndicator.innerHTML = `
                <i class="fas fa-check"></i> 
                Return slip prepared for ${returnItems.length} item(s). Click "Submit Receiving Report" to send for approval.
            `;
            returnSlipSection.querySelector('.card-body').prepend(successIndicator);
            
            console.log('Return slip generation UI updated');
        }, 1000);
    }
}

function closeReceivingForm() {
    document.getElementById('receivingModal').style.display = 'none';
    const form = document.getElementById('receivingForm');
    if (form) form.reset();
    currentReceivingItems = [];
    returnItems = [];
}

function viewReceivingReport(poId) {
    alert(`View receiving report for PO #${poId}`);
}

// ===== DR VIEWER FUNCTIONS =====

function openDRViewer(poId) {
    console.log('Opening DR viewer for PO:', poId);
    
    // Fetch DR details
    fetch(`/api/po-details/${poId}/`)
        .then(response => response.json())
        .then(poData => {
            const drViewerContent = document.getElementById('drViewerContent');
            
            if (poData.delivery_receipts && poData.delivery_receipts.length > 0) {
                const dr = poData.delivery_receipts[0];
                
                let drHtml = `
                    <div class="inventory-modal-info">
                        <h4><i class="fas fa-receipt"></i> Delivery Receipt Details</h4>
                        <div class="dr-details-grid">
                            <div>
                                <p><strong>DR Number:</strong> ${dr.dr_number || 'N/A'}</p>
                                <p><strong>Delivery Date:</strong> ${dr.delivery_date ? new Date(dr.delivery_date).toLocaleDateString() : 'N/A'}</p>
                                <p><strong>Shipping Cost:</strong> ${dr.shipping_cost ? '₱' + parseFloat(dr.shipping_cost).toFixed(2) : 'N/A'}</p>
                            </div>
                            <div>
                                <p><strong>Reference Number:</strong> ${dr.reference_number || 'N/A'}</p>
                                <p><strong>Received By:</strong> ${dr.received_by ? dr.received_by.first_name + ' ' + dr.received_by.last_name : 'N/A'}</p>
                                <p><strong>Delivery Date Recorded:</strong> ${dr.created_at ? new Date(dr.created_at).toLocaleDateString() : 'N/A'}</p>
                            </div>
                        </div>
                    </div>
                `;
                
                // If there's an attached file, show inline viewer
                if (dr.attached_file) {
                    const fileExtension = dr.attached_file.split('.').pop().toLowerCase();
                    const isImage = ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp'].includes(fileExtension);
                    const isPDF = fileExtension === 'pdf';
                    const isDocument = ['doc', 'docx', 'txt', 'rtf'].includes(fileExtension);
                    const isSpreadsheet = ['xls', 'xlsx', 'csv'].includes(fileExtension);
                    
                    drHtml += `
                        <div class="card" style="margin: 20px 0;">
                            <div class="card-header">
                                <h5><i class="fas fa-paperclip"></i> Attached Delivery Receipt File</h5>
                            </div>
                            <div class="card-body">
                                <div class="file-preview-container">
                                    <div class="file-icon">
                                        <i class="fas fa-file-${isPDF ? 'pdf' : isImage ? 'image' : isDocument ? 'word' : isSpreadsheet ? 'excel' : 'alt'} fa-2x" 
                                           style="color: ${isPDF ? '#e74c3c' : isImage ? '#27ae60' : isDocument ? '#2c5aa0' : isSpreadsheet ? '#1d6f42' : '#7f8c8d'}"></i>
                                    </div>
                                    <div class="file-info">
                                        <p><strong>File:</strong> ${dr.attached_file.split('/').pop()}</p>
                                        <p><strong>Type:</strong> ${isPDF ? 'PDF Document' : isImage ? 'Image' : isDocument ? 'Word Document' : isSpreadsheet ? 'Spreadsheet' : 'Document'}</p>
                                    </div>
                                    <div class="file-actions">
                                        <a href="${dr.attached_file}" target="_blank" class="btn btn-primary btn-sm">
                                            <i class="fas fa-download"></i> Download
                                        </a>
                                    </div>
                                </div>
                                
                                <div class="file-viewer-container" style="margin-top: 20px; border: 1px solid #ddd; border-radius: 6px; overflow: hidden;">
                                    <div class="file-viewer-header" style="background: #f8f9fa; padding: 10px 16px; border-bottom: 1px solid #ddd;">
                                        <strong>File Preview</strong>
                                        <small style="float: right; color: #666;">${dr.attached_file.split('/').pop()}</small>
                                    </div>
                                    <div class="file-viewer-content" style="height: 500px; overflow: auto; background: white;">
                `;
                    
                    // File content based on type
                    if (isImage) {
                        drHtml += `
                            <div style="text-align: center; padding: 20px;">
                                <img src="${dr.attached_file}" 
                                     alt="Delivery Receipt Image" 
                                     style="max-width: 100%; max-height: 450px; border: 1px solid #eee; border-radius: 4px;"
                                     onerror="this.style.display='none'; document.getElementById('imageError').style.display='block';">
                                <div id="imageError" style="display: none; color: #e74c3c; padding: 20px;">
                                    <i class="fas fa-exclamation-triangle"></i> Unable to load image. Please download the file to view it.
                                </div>
                            </div>
                        `;
                    } else if (isPDF) {
                        drHtml += `
                            <div style="height: 100%;">
                                <iframe src="${dr.attached_file}#toolbar=0" 
                                        style="width: 100%; height: 100%; border: none;"
                                        onerror="document.getElementById('pdfError').style.display='block';">
                                </iframe>
                                <div id="pdfError" style="display: none; text-align: center; padding: 50px; color: #e74c3c;">
                                    <i class="fas fa-exclamation-triangle fa-2x"></i>
                                    <h4>Unable to load PDF</h4>
                                    <p>Please download the file to view it.</p>
                                    <a href="${dr.attached_file}" target="_blank" class="btn btn-primary">
                                        <i class="fas fa-download"></i> Download PDF
                                    </a>
                                </div>
                            </div>
                        `;
                    } else {
                        // For unsupported file types, show download option
                        drHtml += `
                            <div style="text-align: center; padding: 50px;">
                                <i class="fas fa-file fa-3x" style="color: #bdc3c7; margin-bottom: 20px;"></i>
                                <h4>Preview Not Available</h4>
                                <p>This file type cannot be previewed in the browser.</p>
                                <p class="muted">Please download the file to view its contents.</p>
                                <a href="${dr.attached_file}" target="_blank" class="btn btn-primary">
                                    <i class="fas fa-download"></i> Download File
                                </a>
                            </div>
                        `;
                    }
                    
                    drHtml += `
                                    </div>
                                </div>
                            </div>
                        </div>
                    `;
                } else {
                    drHtml += `
                        <div class="card" style="margin: 20px 0;">
                            <div class="card-header">
                                <h5><i class="fas fa-paperclip"></i> Attached File</h5>
                            </div>
                            <div class="card-body">
                                <div style="text-align: center; padding: 30px; color: #666;">
                                    <i class="fas fa-file-excel fa-3x" style="margin-bottom: 15px;"></i>
                                    <p style="font-style: italic;">No file attached to this delivery receipt.</p>
                                </div>
                            </div>
                        </div>
                    `;
                }
                
                drHtml += `
                    <div class="card">
                        <div class="card-header">
                            <h5><i class="fas fa-clipboard-list"></i> Inspection Instructions</h5>
                        </div>
                        <div class="card-body">
                            <div class="dr-comparison-note">
                                <h6><i class="fas fa-balance-scale"></i> Compare Quantities</h6>
                                <p>1. Check the DR file above for the supplier's delivered quantities</p>
                                <p>2. Compare DR quantities with physical items received</p>
                                <p>3. Input the verified quantities in the "Delivered Qty" column</p>
                                <p>4. Use "Return Qty" column to specify how many items to return</p>
                                <p>5. Accepted quantity is automatically calculated (Delivered - Return)</p>
                            </div>
                            
                            <div style="background: #fff3cd; border-left: 4px solid #ffc107; padding: 12px; margin: 10px 0; border-radius: 4px;">
                                <p style="margin: 0; font-weight: 600; color: #856404;">
                                    <i class="fas fa-exclamation-triangle"></i> Important: 
                                    The "Delivered Qty" should reflect the actual physical count, not necessarily what's on the DR.
                                </p>
                            </div>
                        </div>
                    </div>
                `;
                
                drViewerContent.innerHTML = drHtml;
            } else {
                drViewerContent.innerHTML = `
                    <div class="empty-state">
                        <i class="fas fa-receipt fa-3x" style="color: #bdc3c7; margin-bottom: 20px;"></i>
                        <h3>No Delivery Receipt Found</h3>
                        <p>No delivery receipt information available for this purchase order.</p>
                        <p class="muted">Please check if the PO was properly marked as delivered.</p>
                    </div>
                `;
            }
            
            document.getElementById('drViewerModal').style.display = 'block';
        })
        .catch(error => {
            console.error('Error loading DR details:', error);
            document.getElementById('drViewerContent').innerHTML = `
                <div class="empty-state">
                    <i class="fas fa-exclamation-triangle fa-3x" style="color: #e74c3c; margin-bottom: 20px;"></i>
                    <h3>Error Loading Delivery Receipt</h3>
                    <p>Unable to load delivery receipt information. Please try again.</p>
                    <p class="muted">Error: ${error.message}</p>
                </div>
            `;
        });
}

function closeDRViewer() {
    document.getElementById('drViewerModal').style.display = 'none';
    // Clear the viewer content when closing
    document.getElementById('drViewerContent').innerHTML = '';
}

// ===== EXISTING INVENTORY FUNCTIONS =====

document.addEventListener("DOMContentLoaded", () => {
    const links = document.querySelectorAll('[data-page]');
    const sections = document.querySelectorAll('.page');

    links.forEach(link => {
        link.addEventListener('click', e => {
            e.preventDefault();

            // Remove active class from all links and sections
            links.forEach(l => l.classList.remove('active'));
            sections.forEach(s => s.classList.remove('active'));

            // Add active class to clicked link and target section
            link.classList.add('active');
            const target = document.getElementById(link.dataset.page);
            target.classList.add('active');
        });
    });

    // Handle quick action buttons
    const quickActionBtns = document.querySelectorAll('[data-page]');
    quickActionBtns.forEach(btn => {
        btn.addEventListener('click', (e) => {
            if (btn.hasAttribute('data-page')) {
                e.preventDefault();
                const targetSection = btn.getAttribute('data-page');
                const targetLink = document.querySelector(`[data-page="${targetSection}"]`);
                if (targetLink) {
                    targetLink.click();
                }
            }
        });
    });

    // Add form submission handler for receiving form
    const receivingForm = document.getElementById('receivingForm');
    if (receivingForm) {
        receivingForm.addEventListener('submit', function(e) {
            e.preventDefault();
            submitReceivingForm();
        });
    }

    // Handle iframe loading errors
    document.addEventListener('error', function(e) {
        if (e.target.tagName === 'IFRAME' || e.target.tagName === 'IMG') {
            const errorElement = document.getElementById(e.target.id + 'Error');
            if (errorElement) {
                errorElement.style.display = 'block';
            }
        }
    }, true);
});

function openOverride(id, itemName, currentStock) {
    document.getElementById('modalInventoryId').value = id;
    document.getElementById('modalItemName').textContent = itemName;
    document.getElementById('modalCurrentStock').textContent = currentStock;
    document.getElementById('newQuantity').value = currentStock;
    document.getElementById('overrideModal').style.display = 'block';
}

function closeOverride() {
    document.getElementById('overrideModal').style.display = 'none';
}

// Close modal when clicking outside
window.addEventListener('click', (e) => {
    const modal = document.getElementById('receivingModal');
    if (e.target === modal) {
        closeReceivingForm();
    }
    
    const overrideModal = document.getElementById('overrideModal');
    if (e.target === overrideModal) {
        closeOverride();
    }
    
    const drViewerModal = document.getElementById('drViewerModal');
    if (e.target === drViewerModal) {
        closeDRViewer();
    }
});

// ENHANCED: Form submission with better validation and duplicate handling
function submitReceivingForm() {
    const form = document.getElementById('receivingForm');
    const formData = new FormData(form);
    
    // Validate that delivered quantities are provided
    const invalidItems = currentReceivingItems.filter(item => 
        item.delivered_qty === null || item.delivered_qty === undefined
    );
    
    if (invalidItems.length > 0) {
        alert('Please provide delivered quantities for all items before submitting.');
        return;
    }
    
    // Validate return reasons for items with returns
    const itemsMissingReturnReason = currentReceivingItems.filter(item => 
        item.return_qty > 0 && (!item.return_reason || item.return_reason.trim() === '')
    );
    
    if (itemsMissingReturnReason.length > 0) {
        const itemNames = itemsMissingReturnReason.map(item => item.item.name).join(', ');
        alert(`Please provide return reasons for the following items: ${itemNames}`);
        return;
    }
    
    // Add items data as JSON with enhanced fields
    const itemsData = currentReceivingItems.map((item, index) => {
        // Ensure status is short enough for database
        const shortStatus = item.status.length > 20 ? item.status.substring(0, 20) : item.status;
        
        return {
            po_item_id: item.po_item_id,
            ordered_quantity: item.quantity_ordered,
            delivered_quantity: item.delivered_qty,
            return_quantity: item.return_qty,
            accepted_quantity: item.accepted_qty,
            status: shortStatus, // Ensure it's max 20 chars
            return_reason: item.return_reason || '',
            notes: item.notes || ''
        };
    });
    
    formData.append('items_data', JSON.stringify(itemsData));
    formData.append('inspection_notes', document.getElementById('inspectionNotes')?.value || '');
    
    // Calculate totals for better feedback
    const totalAccepted = currentReceivingItems.reduce((sum, item) => sum + item.accepted_qty, 0);
    const totalReturned = currentReceivingItems.reduce((sum, item) => sum + item.return_qty, 0);
    
    // CRITICAL: Check if we have return items and automatically generate return slip
    if (returnItems.length > 0) {
        formData.append('generate_return_slip', 'true');
        const returnSlipReason = document.getElementById('returnSlipReason')?.value;
        if (!returnSlipReason || returnSlipReason.trim() === '') {
            alert('Please provide a reason for the return slip in the "Return Slip Reason" field.');
            return;
        }
        formData.append('return_slip_reason', returnSlipReason);
        
        console.log('Including return slip data for', returnItems.length, 'items');
    }
    
    console.log('Submitting receiving report with:', {
        items_count: itemsData.length,
        return_items_count: returnItems.length,
        total_accepted: totalAccepted,
        total_returned: totalReturned,
        generate_return_slip: returnItems.length > 0
    });
    
    // Show loading state
    const submitBtn = document.getElementById('submitReceivingBtn');
    if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Submitting...';
    }
    
    // Submit the form
    fetch(form.action, {
        method: 'POST',
        body: formData,
        headers: {
            'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]').value,
            'X-Requested-With': 'XMLHttpRequest'
        }
    })
    .then(response => {
        if (response.ok) {
            return response.json();
        } else {
            throw new Error('Server responded with error: ' + response.status);
        }
    })
    .then(data => {
        console.log('Server response:', data);
        if (data.success) {
            if (data.return_slip_generated) {
                alert(`✅ Receiving report submitted successfully!\n\nReturn slip ${data.return_slip_number} has been generated.\nAccepted: ${data.total_accepted || totalAccepted} items\nReturned: ${data.total_returned || totalReturned} items`);
            } else {
                alert(`✅ Receiving report submitted successfully!\nAccepted: ${totalAccepted} items`);
            }
            // Reload the page to show updated status
            setTimeout(() => {
                window.location.reload();
            }, 2000);
        } else {
            throw new Error(data.error || 'Unknown error occurred');
        }
    })
    .catch(error => {
        console.error('Submission error:', error);
        
        // Handle specific error cases
        if (error.message.includes('duplicate key') || error.message.includes('return_slip_number')) {
            alert('❌ Error: A return slip with this number already exists. Please try submitting again.');
        } else if (error.message.includes('value too long')) {
            alert('❌ Error: Some data is too long for the database. Please contact support.');
        } else {
            alert('❌ Error submitting receiving report: ' + error.message);
        }
        
        // Reset button state
        if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.innerHTML = '<i class="fas fa-paper-plane"></i> Submit Receiving Report';
        }
    });
    
    return false;
}

// Replace the existing form submit handler in DOMContentLoaded
document.addEventListener('DOMContentLoaded', function() {
    // EXISTING CODE - Page navigation and section activation
    const links = document.querySelectorAll('[data-page]');
    const sections = document.querySelectorAll('.page');

    links.forEach(link => {
        link.addEventListener('click', e => {
            e.preventDefault();

            // Remove active class from all links and sections
            links.forEach(l => l.classList.remove('active'));
            sections.forEach(s => s.classList.remove('active'));

            // Add active class to clicked link and target section
            link.classList.add('active');
            const target = document.getElementById(link.dataset.page);
            target.classList.add('active');
        });
    });

    // EXISTING CODE - Handle quick action buttons
    const quickActionBtns = document.querySelectorAll('[data-page]');
    quickActionBtns.forEach(btn => {
        btn.addEventListener('click', (e) => {
            if (btn.hasAttribute('data-page')) {
                e.preventDefault();
                const targetSection = btn.getAttribute('data-page');
                const targetLink = document.querySelector(`[data-page="${targetSection}"]`);
                if (targetLink) {
                    targetLink.click();
                }
            }
        });
    });

    // EXISTING CODE - URL section activation
    try {
        const params = new URLSearchParams(window.location.search);
        let section = params.get('section') || '';
        if (!section && window.location.hash) section = window.location.hash.replace('#','');
        if (section) {
            const link = document.querySelector('[data-page="'+section+'"]');
            if (link) {
                link.click();
            } else {
                const target = document.getElementById(section);
                if (target) {
                    document.querySelectorAll('[data-page]').forEach(a=>a.classList.remove('active'));
                    const sidebarLink = document.querySelector('[data-page="'+section+'"]');
                    if (sidebarLink) sidebarLink.classList.add('active');
                    document.querySelectorAll('.page').forEach(p=>p.classList.remove('active'));
                    target.classList.add('active');
                }
            }
        }
    } catch (err) {
        console.warn('Failed to activate section from URL', err);
    }

    // EXISTING CODE - Delivery modal date setting
    const today = new Date().toISOString().split('T')[0];
    const dateField = document.getElementById('deliveryDate');
    if (dateField && !dateField.value) {
        dateField.value = today;
    }

    // EXISTING CODE - Iframe error handling
    document.addEventListener('error', function(e) {
        if (e.target.tagName === 'IFRAME' || e.target.tagName === 'IMG') {
            const errorElement = document.getElementById(e.target.id + 'Error');
            if (errorElement) {
                errorElement.style.display = 'block';
            }
        }
    }, true);

    // RECEIVING FORM SUBMISSION HANDLER
    const receivingForm = document.getElementById('receivingForm');
    if (receivingForm) {
        receivingForm.addEventListener('submit', function(e) {
            e.preventDefault();
            submitReceivingForm();
        });
    }

    // EXISTING CODE - Modal close handlers
    window.addEventListener('click', (e) => {
        const modal = document.getElementById('receivingModal');
        if (e.target === modal) {
            closeReceivingForm();
        }
        
        const overrideModal = document.getElementById('overrideModal');
        if (e.target === overrideModal) {
            closeOverride();
        }
        
        const drViewerModal = document.getElementById('drViewerModal');
        if (e.target === drViewerModal) {
            closeDRViewer();
        }
    });
});
