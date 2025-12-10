// ===== RECEIVING INSPECTION FUNCTIONS =====
// These must be at the top level so they're globally available

let currentReceivingItems = [];
let returnItems = [];

// ===== REQUISITION FORM FUNCTIONS =====
let requisitionSelectedItems = [];
let requisitionItemBoxCounter = 1;
let isRequisitionFormInitialized = false; // Flag to track initialization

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

// ===== REQUISITION FORM FUNCTIONS =====

// Initialize requisition form - UPDATED
function initRequisitionForm() {
    console.log('Initializing requisition form...');
    
    // PREVENT MULTIPLE INITIALIZATIONS
    if (isRequisitionFormInitialized) {
        console.log('Requisition form already initialized. Skipping...');
        return;
    }
    
    // Set date requested
    const now = new Date();
    const formattedDate = now.toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'long',
        day: 'numeric'
    });
    const dateField = document.getElementById('date-requested');
    if (dateField) dateField.value = formattedDate;

    // Set min date for needed_by
    const today = new Date().toISOString().split('T')[0];
    const dateNeededField = document.querySelector('input[name="needed_by"]');
    if (dateNeededField) {
        dateNeededField.min = today;
    }

    // Initialize supplier items from JSON
    try {
        const supplierItemsJson = document.getElementById('supplier_items_json');
        if (supplierItemsJson && supplierItemsJson.textContent) {
            window.supplierItems = JSON.parse(supplierItemsJson.textContent);
            console.log('Loaded supplier items:', window.supplierItems.length);
            
            // Populate supplier and category filters for all existing item boxes
            document.querySelectorAll('.item-box').forEach(itemBox => {
                populateSupplierFilterInBox(itemBox);
                populateCategoryFilterInBox(itemBox);
                populateItemsTableInBox(itemBox);
            });
        } else {
            console.error('No supplier items JSON found');
            window.supplierItems = [];
        }
    } catch (e) {
        console.error('Error parsing supplier items JSON:', e);
        window.supplierItems = [];
    }

    // Setup event listeners
    setupRequisitionEventListeners();
    
    // MARK AS INITIALIZED
    isRequisitionFormInitialized = true;
    console.log('Requisition form initialization complete.');
}

// Setup event listeners for requisition form - FIXED
function setupRequisitionEventListeners() {
    console.log('Setting up requisition event listeners...');
    
    // Clear any existing global event listeners first
    document.removeEventListener('input', handleGlobalSearch);
    document.removeEventListener('change', handleFilterChange);
    document.removeEventListener('click', handleApplyFilters);
    
    // Add new event listeners using event delegation
    document.addEventListener('input', handleGlobalSearch);
    document.addEventListener('change', handleFilterChange);
    document.addEventListener('click', handleApplyFilters);
    
    // Add button listeners
    const addItemBtn = document.getElementById('addItem');
    if (addItemBtn) {
        addItemBtn.addEventListener('click', addNewRequisitionItemBox);
    }
    
    const addAnotherItemBtn = document.querySelector('.add-another-item-btn');
    if (addAnotherItemBtn) {
        addAnotherItemBtn.addEventListener('click', addNewRequisitionItemBox);
    }
    
    const requisitionForm = document.getElementById('requisitionForm');
    if (requisitionForm) {
        requisitionForm.addEventListener('submit', validateRequisitionForm);
    }
}

// Event handler functions for event delegation - NEW
function handleGlobalSearch(e) {
    if (e.target.classList.contains('global-items-search')) {
        console.log('Global search triggered');
        clearTimeout(window.searchTimeout);
        window.searchTimeout = setTimeout(() => {
            filterRequisitionItemsTable();
        }, 300);
    }
}

function handleFilterChange(e) {
    if (e.target.classList.contains('supplier-filter-select') || 
        e.target.classList.contains('category-filter-select')) {
        console.log('Filter change triggered');
        filterRequisitionItemsTable();
    }
}

function handleApplyFilters(e) {
    if (e.target.classList.contains('apply-filters-btn')) {
        console.log('Apply filters button clicked');
        e.preventDefault();
        filterRequisitionItemsTable();
    }
}

// Filter items table based on search and filters - FIXED
function filterRequisitionItemsTable() {
    console.log('Filtering items table...');
    
    // Find ALL active item boxes
    const activeItemBoxes = document.querySelectorAll('.item-box');
    
    activeItemBoxes.forEach((itemBox, boxIndex) => {
        // Get filter values from THIS specific item box
        const globalSearch = itemBox.querySelector('.global-items-search');
        const supplierFilter = itemBox.querySelector('.supplier-filter-select');
        const categoryFilter = itemBox.querySelector('.category-filter-select');
        
        if (!globalSearch && !supplierFilter && !categoryFilter) {
            console.log(`No filters found in item box ${boxIndex}`);
            return;
        }
        
        const searchTerm = globalSearch ? globalSearch.value.trim().toLowerCase() : '';
        const supplierId = supplierFilter ? supplierFilter.value : '';
        const category = categoryFilter ? categoryFilter.value : '';
        
        console.log(`Box ${boxIndex} - Search: "${searchTerm}", Supplier: ${supplierId}, Category: ${category}`);
        
        // Get the items table within this specific item box
        const itemsTableBody = itemBox.querySelector('.items-table-body');
        if (!itemsTableBody) {
            console.log(`No items table body in box ${boxIndex}`);
            return;
        }
        
        const rows = itemsTableBody.querySelectorAll('tr');
        let visibleCount = 0;
        
        rows.forEach(row => {
            // Skip rows that have no data
            if (!row.dataset.itemId) return;
            
            const itemName = row.cells[0].textContent.toLowerCase();
            const categoryCell = row.cells[1].textContent.toLowerCase();
            const supplierCell = row.cells[2].textContent.toLowerCase();
            const rowSupplierId = row.dataset.supplierId || '';
            const rowCategory = row.dataset.category || '';
            
            const matchesSearch = !searchTerm || 
                itemName.includes(searchTerm) || 
                categoryCell.includes(searchTerm) ||
                supplierCell.includes(searchTerm);
            
            const matchesSupplier = !supplierId || rowSupplierId === supplierId;
            const matchesCategory = !category || 
                rowCategory.toLowerCase().includes(category.toLowerCase()) ||
                categoryCell.includes(category.toLowerCase());
            
            if (matchesSearch && matchesSupplier && matchesCategory) {
                row.style.display = '';
                visibleCount++;
            } else {
                row.style.display = 'none';
            }
        });
        
        console.log(`Box ${boxIndex}: ${visibleCount} items visible out of ${rows.length}`);
        
        // Show/hide no results message in this specific item box
        const noResults = itemBox.querySelector('.items-no-results');
        if (noResults) {
            if (visibleCount === 0) {
                noResults.style.display = 'block';
                // Update the message based on filters
                let message = 'No items found.';
                if (supplierId) {
                    const supplierName = supplierFilter ? supplierFilter.options[supplierFilter.selectedIndex]?.text : 'this supplier';
                    message = `No items found for ${supplierName}. Try changing filters or search.`;
                }
                noResults.innerHTML = `
                    <div style="text-align: center; padding: 20px; color: #666;">
                        <i class="fas fa-exclamation-triangle"></i> ${message}
                    </div>
                `;
            } else {
                noResults.style.display = 'none';
            }
        }
        
        // Show supplier filter status if filtered
        const filterStatus = itemBox.querySelector('.filter-status');
        if (!filterStatus) {
            // Create filter status element if it doesn't exist
            const statusDiv = document.createElement('div');
            statusDiv.className = 'filter-status';
            statusDiv.style.cssText = 'font-size: 12px; color: #666; margin-top: 5px; font-style: italic;';
            itemBox.querySelector('.items-table-container')?.appendChild(statusDiv);
        }
        
        const statusElement = itemBox.querySelector('.filter-status');
        if (statusElement && supplierId) {
            const supplierName = supplierFilter ? supplierFilter.options[supplierFilter.selectedIndex]?.text : 'Selected Supplier';
            statusElement.textContent = `Showing items from ${supplierName}`;
        } else if (statusElement) {
            statusElement.textContent = 'Showing all items';
        }
    });
}

// NEW FUNCTION: Add another item from the same supplier - UPDATED
function addAnotherItemFromSupplier(itemBox) {
    if (!itemBox) return;
    
    const selectedDetails = itemBox.querySelector('.selected-item-details');
    if (!selectedDetails || selectedDetails.style.display !== 'block') {
        // If no item is selected, just add a new empty box
        addNewRequisitionItemBox();
        return;
    }
    
    // Get the current supplier ID from the selected item
    const supplierIdHidden = itemBox.querySelector('.supplier-id-hidden');
    const currentSupplierId = supplierIdHidden ? supplierIdHidden.value : '';
    
    // Get the current supplier name
    const supplierInput = itemBox.querySelector('.supplier-input');
    const currentSupplierName = supplierInput ? supplierInput.value : '';
    
    // Create a new item box
    const newItemBox = addNewRequisitionItemBox();
    if (!newItemBox) return;
    
    // Set the supplier filter to the current supplier in the NEW box
    if (currentSupplierId) {
        const supplierFilter = newItemBox.querySelector('.supplier-filter-select');
        if (supplierFilter) {
            supplierFilter.value = currentSupplierId;
            console.log('Setting supplier filter in new box to:', currentSupplierId);
        }
        
        // Clear other filters in the new box
        const categoryFilter = newItemBox.querySelector('.category-filter-select');
        if (categoryFilter) {
            categoryFilter.value = '';
        }
        
        const searchInput = newItemBox.querySelector('.global-items-search');
        if (searchInput) {
            searchInput.value = '';
        }
        
        // Apply filters to show items from this supplier in the NEW box
        filterRequisitionItemsTable();
        
        // Show a notification about the filter
        const statusElement = newItemBox.querySelector('.filter-status');
        if (statusElement && currentSupplierName) {
            statusElement.textContent = `Showing items from ${currentSupplierName}`;
        }
    }
    
    // Scroll to the new item box
    newItemBox.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

// Select an item
function selectRequisitionItem(itemIndex) {
    if (!window.supplierItems || !window.supplierItems[itemIndex]) {
        alert('Item not found. Please refresh the page and try again.');
        return;
    }
    
    const item = window.supplierItems[itemIndex];
    
    // Check if item has a supplier
    if (!item.supplier_id || item.supplier__name === 'No active supplier') {
        const confirmProceed = confirm(
            'This item has no active supplier. \n\n' +
            'If you proceed, the requisition will be created without a specific supplier. ' +
            'Purchasing will need to find a supplier for this item. \n\n' +
            'Do you want to continue?'
        );
        
        if (!confirmProceed) {
            return;
        }
    }
    
    // Find the active item box (first one without selected item or create new)
    let itemBox = document.querySelector('.item-box .selected-item-details:not([style*="display: block"])')?.closest('.item-box');
    if (!itemBox) {
        itemBox = addNewRequisitionItemBox();
    }
    
    if (!itemBox) return;
    
    // Populate item details
    const selectedDetails = itemBox.querySelector('.selected-item-details');
    const inputs = {
        item: itemBox.querySelector('.item-input'),
        category: itemBox.querySelector('.category-input'),
        supplier: itemBox.querySelector('.supplier-input'),
        unit: itemBox.querySelector('.unit-input'),
        unitCost: itemBox.querySelector('.unit-cost-input'),
        totalCost: itemBox.querySelector('.total-cost'),
        quantity: itemBox.querySelector('.quantity-input'),
        itemIdHidden: itemBox.querySelector('.item-id-hidden'),
        categoryHidden: itemBox.querySelector('.category-hidden'),
        supplierNameHidden: itemBox.querySelector('.supplier-name-hidden'),
        unitHidden: itemBox.querySelector('.unit-hidden'),
        supplierIdHidden: itemBox.querySelector('.supplier-id-hidden')
    };
    
    // Set visible values
    inputs.item.value = item.item__name;
    inputs.category.value = item.item__category__name || '';
    inputs.supplier.value = item.supplier__name || 'No supplier selected';
    inputs.unit.value = item.item__unit || 'pcs';
    inputs.unitCost.value = parseFloat(item.item__unit_cost || 0).toFixed(2);
    inputs.quantity.value = 1;
    inputs.totalCost.value = (parseFloat(inputs.unitCost.value) * 1).toFixed(2);
    
    // Set hidden values
    inputs.itemIdHidden.value = item.item_id;
    inputs.categoryHidden.value = item.item__category__name || '';
    inputs.supplierNameHidden.value = item.supplier__name || '';
    inputs.unitHidden.value = item.item__unit || 'pcs';
    inputs.supplierIdHidden.value = item.supplier_id || '';
    
    // Show selected details
    selectedDetails.style.display = 'block';
    
    // Update grand total
    updateRequisitionGrandTotal();
    
    // Scroll to show the selected item
    selectedDetails.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    
    console.log('Selected item:', item.item__name, 'Supplier:', item.supplier__name);
}

// Show item selection (hide selected details) - UPDATED
function showRequisitionItemSelection(itemBox) {
    if (!itemBox) return;
    
    const selectedDetails = itemBox.querySelector('.selected-item-details');
    if (selectedDetails) {
        selectedDetails.style.display = 'none';
        
        // Clear the inputs
        const inputs = selectedDetails.querySelectorAll('input, textarea');
        inputs.forEach(input => {
            if (!input.classList.contains('readonly')) {
                input.value = '';
            }
        });
        
        // Scroll to top of item box
        itemBox.querySelector('.items-table-container')?.scrollIntoView({ 
            behavior: 'smooth', 
            block: 'start' 
        });
    }
}

// Add new item box with independent filters - UPDATED
function addNewRequisitionItemBox() {
    console.log('Adding new requisition item box...');
    
    const itemsContainer = document.getElementById('reqItems');
    if (!itemsContainer) {
        console.error('No items container found');
        return null;
    }
    
    const firstItemBox = document.querySelector('.item-box');
    if (!firstItemBox) {
        console.error('No first item box found to clone');
        return null;
    }
    
    // Clone the first item box
    const newItemBox = firstItemBox.cloneNode(true);
    requisitionItemBoxCounter++;
    
    console.log('New item box cloned, counter:', requisitionItemBoxCounter);
    
    // Clear selected details
    const selectedDetails = newItemBox.querySelector('.selected-item-details');
    if (selectedDetails) {
        selectedDetails.style.display = 'none';
        
        // Clear inputs except filters
        const inputs = newItemBox.querySelectorAll('input, textarea, select');
        inputs.forEach(input => {
            // FIX: Use consistent array notation for Django
            if (input.name && (input.name.includes('item_id') || input.name.includes('supplier_id') || 
                input.name.includes('quantity') || input.name.includes('unit_cost') || 
                input.name.includes('specifications') || input.name.includes('unit') || 
                input.name.includes('category') || input.name.includes('supplier_name') || 
                input.name.includes('total_cost'))) {
                // Ensure all array fields use simple [] notation without indexes
                const baseName = input.name.replace(/\[\d*\]/, '');
                input.name = baseName + '[]';
                console.log(`Renamed field to: ${input.name}`);
            }
            
            // Clear value if it's not a filter or search box
            if (input.type !== 'hidden' && 
                !input.classList.contains('supplier-filter-select') &&
                !input.classList.contains('category-filter-select') &&
                !input.classList.contains('global-items-search')) {
                input.value = '';
            }
        });
    }
    
    // Setup remove button
    const removeBtn = newItemBox.querySelector('.remove-item');
    if (removeBtn) {
        removeBtn.addEventListener('click', function(e) {
            e.preventDefault();
            removeRequisitionItemBox(newItemBox);
        });
    }
    
    // Add event listener for quantity input
    const quantityInput = newItemBox.querySelector('.quantity-input');
    if (quantityInput) {
        quantityInput.addEventListener('input', function() {
            updateRequisitionItemCost(this);
        });
    }
    
    // Add to container
    itemsContainer.appendChild(newItemBox);
    
    // Populate supplier and category filters
    populateSupplierFilterInBox(newItemBox);
    populateCategoryFilterInBox(newItemBox);
    
    // Re-populate items table
    populateItemsTableInBox(newItemBox);
    
    // Setup search input event listener
    const searchInput = newItemBox.querySelector('.global-items-search');
    if (searchInput) {
        searchInput.addEventListener('input', function() {
            console.log('Search input in new box changed');
            filterRequisitionItemsTable();
        });
    }
    
    return newItemBox;
}

// Helper function to populate supplier filter in a specific box - FIXED
function populateSupplierFilterInBox(itemBox) {
    const supplierFilter = itemBox.querySelector('.supplier-filter-select');
    if (!supplierFilter || !window.supplierItems) {
        console.log('No supplier filter found or no supplier items loaded');
        return;
    }
    
    console.log('Populating supplier filter for item box');
    
    // Store current value if it exists
    const currentValue = supplierFilter.value;
    
    // Clear existing options except the first one
    while (supplierFilter.options.length > 1) {
        supplierFilter.remove(1);
    }
    
    // Get unique suppliers
    const uniqueSuppliers = {};
    window.supplierItems.forEach(item => {
        if (item.supplier_id && item.supplier__name) {
            // Only add if not already added (avoid duplicates)
            if (!uniqueSuppliers[item.supplier_id]) {
                uniqueSuppliers[item.supplier_id] = item.supplier__name;
            }
        }
    });
    
    console.log('Unique suppliers found:', Object.keys(uniqueSuppliers).length);
    
    // Add suppliers sorted alphabetically
    Object.keys(uniqueSuppliers).sort((a, b) => {
        return uniqueSuppliers[a].localeCompare(uniqueSuppliers[b]);
    }).forEach(supplierId => {
        const option = document.createElement('option');
        option.value = supplierId;
        option.textContent = uniqueSuppliers[supplierId];
        supplierFilter.appendChild(option);
    });
    
    // Restore previous value if it still exists
    if (currentValue && Array.from(supplierFilter.options).some(opt => opt.value === currentValue)) {
        supplierFilter.value = currentValue;
    }
    
    // Add event listener for filter change
    supplierFilter.addEventListener('change', function() {
        console.log('Supplier filter changed:', this.value);
        filterRequisitionItemsTable();
    });
}

// Add a populateCategoryFilterInBox function - NEW
function populateCategoryFilterInBox(itemBox) {
    const categoryFilter = itemBox.querySelector('.category-filter-select');
    if (!categoryFilter || !window.supplierItems) return;
    
    // Store current value
    const currentValue = categoryFilter.value;
    
    // Clear existing options except the first one
    while (categoryFilter.options.length > 1) {
        categoryFilter.remove(1);
    }
    
    // Get unique categories
    const uniqueCategories = {};
    window.supplierItems.forEach(item => {
        const category = item.item__category__name || 'Uncategorized';
        if (category && !uniqueCategories[category]) {
            uniqueCategories[category] = category;
        }
    });
    
    // Add categories sorted alphabetically
    Object.keys(uniqueCategories).sort().forEach(category => {
        const option = document.createElement('option');
        option.value = category;
        option.textContent = category;
        categoryFilter.appendChild(option);
    });
    
    // Restore previous value
    if (currentValue) {
        categoryFilter.value = currentValue;
    }
    
    // Add event listener
    categoryFilter.addEventListener('change', function() {
        console.log('Category filter changed:', this.value);
        filterRequisitionItemsTable();
    });
}

// Populate items table in a specific item box - UPDATED
function populateItemsTableInBox(itemBox) {
    const tbody = itemBox.querySelector('.items-table-body');
    if (!tbody) return;
    
    tbody.innerHTML = '';
    
    if (!window.supplierItems || window.supplierItems.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="7" class="text-center" style="padding: 20px; color: #666;">
                    <i class="fas fa-exclamation-triangle"></i> No items available. Please add items through the "Add New Item" section first.
                </td>
            </tr>
        `;
        return;
    }
    
    // Group items by name to show with multiple suppliers
    const itemsByName = {};
    window.supplierItems.forEach((item, index) => {
        const itemKey = item.item__name;
        if (!itemsByName[itemKey]) {
            itemsByName[itemKey] = [];
        }
        itemsByName[itemKey].push({...item, originalIndex: index});
    });
    
    // Create rows for each item (with multiple supplier options)
    Object.keys(itemsByName).forEach(itemName => {
        const suppliers = itemsByName[itemName];
        
        suppliers.forEach((item, supplierIndex) => {
            const row = document.createElement('tr');
            row.dataset.itemId = item.item_id;
            row.dataset.supplierId = item.supplier_id;
            row.dataset.category = item.item__category__name || '';
            row.dataset.supplierName = item.supplier__name || '';
            row.dataset.originalIndex = item.originalIndex;
            
            // Stock status indicator
            let stockIndicator = '';
            const stockOnHand = item.stock_on_hand || 0;
            if (stockOnHand > 20) {
                stockIndicator = `<span class="badge badge-success">${stockOnHand}</span>`;
            } else if (stockOnHand > 0) {
                stockIndicator = `<span class="badge badge-warning">${stockOnHand} (Low)</span>`;
            } else {
                stockIndicator = `<span class="badge badge-secondary">No stock</span>`;
            }
            
            row.innerHTML = `
                <td>${item.item__name}</td>
                <td>${item.item__category__name || 'Uncategorized'}</td>
                <td>${item.supplier__name || 'Unknown Supplier'}</td>
                <td>${item.item__unit || 'pcs'}</td>
                <td style="text-align: right;">₱${parseFloat(item.item__unit_cost || 0).toFixed(2)}</td>
                <td style="text-align: right;">${stockIndicator}</td>
                <td style="text-align: center;">
                    <button type="button" class="btn btn-primary btn-sm select-item-btn" 
                            data-index="${item.originalIndex}">
                        <i class="fas fa-plus"></i> Select
                    </button>
                </td>
            `;
            tbody.appendChild(row);
        });
    });
    
    // Add filter status indicator
    const existingStatus = itemBox.querySelector('.filter-status');
    if (existingStatus) {
        existingStatus.remove();
    }
}

// Remove item box
function removeRequisitionItemBox(itemBox) {
    if (!itemBox) return;
    
    const itemsContainer = document.getElementById('reqItems');
    const allItemBoxes = document.querySelectorAll('.item-box');
    
    // Don't remove the last item box
    if (allItemBoxes.length <= 1) {
        // Instead of removing, clear the selected item
        showRequisitionItemSelection(itemBox);
        return;
    }
    
    if (itemsContainer && itemBox.parentNode === itemsContainer) {
        itemsContainer.removeChild(itemBox);
        updateRequisitionGrandTotal();
    }
}

// Update item cost when quantity changes
function updateRequisitionItemCost(quantityInput) {
    const itemBox = quantityInput.closest('.item-box');
    if (!itemBox) return;
    
    const unitCostInput = itemBox.querySelector('.unit-cost-input');
    const totalCostInput = itemBox.querySelector('.total-cost');
    
    if (unitCostInput && totalCostInput) {
        const quantity = parseFloat(quantityInput.value) || 0;
        const unitCost = parseFloat(unitCostInput.value) || 0;
        const totalCost = quantity * unitCost;
        
        totalCostInput.value = totalCost.toFixed(2);
        updateRequisitionGrandTotal();
    }
}

// Update grand total
function updateRequisitionGrandTotal() {
    const totalCostInputs = document.querySelectorAll('.total-cost');
    let grandTotal = 0;
    
    totalCostInputs.forEach(input => {
        const value = parseFloat(input.value) || 0;
        grandTotal += value;
    });
    
    const grandTotalElement = document.getElementById('grandTotal');
    if (grandTotalElement) {
        grandTotalElement.textContent = `₱${grandTotal.toFixed(2)}`;
    }
}

// Validate requisition form before submission - UPDATED WITH DEBUG LOGGING
function validateRequisitionForm(e) {
    console.log('=== FORM SUBMISSION DEBUG ===');
    
    const title = document.getElementById('requisition-title');
    const description = document.getElementById('requisition-description');
    const neededBy = document.querySelector('input[name="needed_by"]');
    const priorityLevel = document.querySelector('select[name="priority_level"]');
    const requisitionType = document.querySelector('select[name="type"]');
    
    // Check basic fields
    if (!title || !title.value.trim()) {
        alert('Please enter a requisition title.');
        e.preventDefault();
        title.focus();
        return false;
    }
    
    if (!description || !description.value.trim()) {
        alert('Please enter a requisition description.');
        e.preventDefault();
        description.focus();
        return false;
    }
    
    if (!neededBy || !neededBy.value) {
        alert('Please select a date needed.');
        e.preventDefault();
        neededBy.focus();
        return false;
    }
    
    if (!priorityLevel || !priorityLevel.value) {
        alert('Please select a priority level.');
        e.preventDefault();
        priorityLevel.focus();
        return false;
    }
    
    if (!requisitionType || !requisitionType.value) {
        alert('Please select a requisition type.');
        e.preventDefault();
        requisitionType.focus();
        return false;
    }
    
    // Check if at least one item is selected
    const selectedItems = document.querySelectorAll('.selected-item-details[style*="display: block"]');
    console.log(`Found ${selectedItems.length} selected items`);
    
    if (selectedItems.length === 0) {
        alert('Please select at least one item for the requisition.');
        e.preventDefault();
        return false;
    }
    
    // Debug: Log all form data
    const formData = new FormData(document.getElementById('requisitionForm'));
    console.log('Form data entries:');
    for (let [key, value] of formData.entries()) {
        console.log(`${key}: ${value}`);
    }
    
    // Count items
    const itemIds = formData.getAll('item_id[]');
    const quantities = formData.getAll('quantity[]');
    const supplierIds = formData.getAll('supplier_id[]');
    
    console.log(`Item IDs: ${itemIds.length} (${itemIds.join(', ')})`);
    console.log(`Quantities: ${quantities.length} (${quantities.join(', ')})`);
    console.log(`Supplier IDs: ${supplierIds.length} (${supplierIds.join(', ')})`);
    
    if (itemIds.length === 0) {
        alert('No items found in the form. Please select at least one item.');
        e.preventDefault();
        return false;
    }
    
    // Validate each selected item has a quantity
    let allItemsValid = true;
    selectedItems.forEach((details, index) => {
        const quantityInput = details.querySelector('.quantity-input');
        if (!quantityInput || !quantityInput.value || parseFloat(quantityInput.value) <= 0) {
            alert(`Please enter a valid quantity for item ${index + 1}.`);
            allItemsValid = false;
            if (quantityInput) quantityInput.focus();
        }
    });
    
    if (!allItemsValid) {
        e.preventDefault();
        return false;
    }
    
    console.log('Form validation passed.');
    console.log(`Submitting ${itemIds.length} items to server`);
    console.log('=== END DEBUG ===');
    
    return true;
}

// Clean up requisition form event listeners
function cleanupRequisitionForm() {
    console.log('Cleaning up requisition form...');
    isRequisitionFormInitialized = false;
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
            
            // Initialize requisition form if we're on the create-requisition page
            if (link.dataset.page === 'create-requisition') {
                console.log('Switching to create-requisition page, initializing form...');
                // Reset initialization flag
                isRequisitionFormInitialized = false;
                // Initialize requisition form
                setTimeout(() => {
                    initRequisitionForm();
                }, 100);
            }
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
    
    // Delegated events for dynamic elements (must be inside DOMContentLoaded)
    document.addEventListener('click', function(e) {
        // Select item button
        if (e.target.closest('.select-item-btn')) {
            const btn = e.target.closest('.select-item-btn');
            const index = btn.getAttribute('data-index');
            selectRequisitionItem(index);
        }
        
        // Change item button - shows all items (normal behavior)
        if (e.target.closest('.change-item-btn')) {
            const itemBox = e.target.closest('.item-box');
            showRequisitionItemSelection(itemBox);
        }
        
        // Add another from supplier button - creates new box with same supplier filter
        if (e.target.closest('.add-another-from-supplier-btn')) {
            const itemBox = e.target.closest('.item-box');
            addAnotherItemFromSupplier(itemBox);
        }
        
        // Remove item box
        if (e.target.closest('.remove-item')) {
            e.preventDefault();
            removeRequisitionItemBox(e.target.closest('.item-box'));
        }
        
        // Quantity input changes
        if (e.target.closest('.quantity-input')) {
            const quantityInput = e.target.closest('.quantity-input');
            updateRequisitionItemCost(quantityInput);
        }
    });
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
    
    const deliveryModal = document.getElementById('deliveryModal');
    if (e.target === deliveryModal) {
        closeDeliveryModal();
    }
});

// ENHANCED: Form submission with better validation and duplicate handling
function submitReceivingForm() {
    // PREVENT DUPLICATE SUBMISSION
    const submitBtn = document.getElementById('submitReceivingBtn');
    if (submitBtn && submitBtn.disabled) {
        return false;
    }
    
    const form = document.getElementById('receivingForm');
    const formData = new FormData(form);
    
    // Get the PO ID from the hidden input
    const poId = document.getElementById('receivingPOId').value;
    
    // Validate PO ID
    if (!poId || poId === '0' || isNaN(poId)) {
        alert('❌ Error: Invalid PO ID. Please reload the page and try again.');
        return false;
    }
    
    // Validate that delivered quantities are provided
    const invalidItems = currentReceivingItems.filter(item => 
        item.delivered_qty === null || item.delivered_qty === undefined
    );
    
    if (invalidItems.length > 0) {
        alert('Please provide delivered quantities for all items before submitting.');
        return false;
    }
    
    // Validate return reasons for items with returns
    const itemsMissingReturnReason = currentReceivingItems.filter(item => 
        item.return_qty > 0 && (!item.return_reason || item.return_reason.trim() === '')
    );
    
    if (itemsMissingReturnReason.length > 0) {
        const itemNames = itemsMissingReturnReason.map(item => item.item.name).join(', ');
        alert(`Please provide return reasons for the following items: ${itemNames}`);
        return false;
    }
    
    // Add items data as JSON with enhanced fields
    const itemsData = currentReceivingItems.map((item, index) => {
        // Ensure status is short enough for database (max 20 chars)
        const shortStatus = item.status.length > 20 ? item.status.substring(0, 20) : item.status;
        
        return {
            po_item_id: item.po_item_id,
            ordered_quantity: item.quantity_ordered,
            delivered_quantity: item.delivered_qty,
            return_quantity: item.return_qty,
            accepted_quantity: item.accepted_qty,
            status: shortStatus,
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
            return false;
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
    
    // Show loading state and disable button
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
            // Show success message
            alert(data.return_slip_generated 
                ? `✅ Receiving report submitted! Return slip ${data.return_slip_number} generated.`
                : '✅ Receiving report submitted successfully!');
            
            // Close modal
            closeReceivingForm();
            
            // RELOAD THE ENTIRE PAGE - SIMPLE & EFFECTIVE
            window.location.reload();

            
            // Try client-side navigation first
            const receivingTab = document.querySelector('[data-page="receiving-inspection"]');
            if (receivingTab) {
                receivingTab.click();
                // Attempt to reload the receiving-inspection content via AJAX helper
                setTimeout(() => {
                    if (typeof loadReceivingInspection === 'function') {
                        loadReceivingInspection();
                    } else {
                        window.location.reload();
                    }
                }, 500);
            } else {
                // Fallback: reload the page which will naturally show the updated data
                window.location.reload();
            }
            
            return;
        } else {
             // Re-enable button on error
             if (submitBtn) {
                 submitBtn.disabled = false;
                 submitBtn.innerHTML = '<i class="fas fa-paper-plane"></i> Submit Receiving Report';
             }
             throw new Error(data.error || 'Unknown error occurred');
         }
     })
     .catch(error => {
         // Re-enable button on error
         if (submitBtn) {
             submitBtn.disabled = false;
             submitBtn.innerHTML = '<i class="fas fa-paper-plane"></i> Submit Receiving Report';
         }
         
         // Handle specific error cases
         if (error.message.includes('duplicate key') || error.message.includes('return_slip_number')) {
             alert('❌ Error: A return slip with this number already exists. Please try submitting again.');
         } else if (error.message.includes('value too long')) {
             alert('❌ Error: Some data is too long for the database. Please contact support.');
         } else if (error.message.includes('Purchase order not found')) {
             alert('❌ Error: Purchase order not found.');
         } else if (error.message.includes('already exists')) {
             alert('❌ Error: ' + error.message);
         } else {
             alert('❌ Error submitting receiving report: ' + error.message);
         }
     });
     
     return false;
 }
 
// NEW helper: Try to reload receiving inspection section via AJAX and show stored message
function loadReceivingInspection() {
    const section = document.getElementById('receiving-inspection');
    const url = '/dashboard/inventory/receiving-inspection/'; // adjust if your route differs
    if (!section) {
        window.location.reload();
        return;
    }

    fetch(url, {
        credentials: 'same-origin',
        headers: { 'X-Requested-With': 'XMLHttpRequest' }
    })
    .then(resp => {
        if (!resp.ok) throw new Error('Failed to load receiving inspection');
        return resp.text();
    })
    .then(html => {
        section.innerHTML = html;
        const msg = sessionStorage.getItem('receiving_success_message');
        if (msg) {
            const alertDiv = document.createElement('div');
            alertDiv.className = 'alert alert-success';
            alertDiv.textContent = msg;
            section.prepend(alertDiv);
            sessionStorage.removeItem('receiving_success_message');
        }
    })
    .catch(err => {
        console.warn('AJAX reload failed, falling back to full reload', err);
        window.location.reload();
    });
}

// Helper function for closing delivery modal (if exists)
function closeDeliveryModal() {
    const deliveryModal = document.getElementById('deliveryModal');
    if (deliveryModal) {
        deliveryModal.style.display = 'none';
    }
}

// STOCK FORECASTING FUNCTIONS
function filterForecastTable() {
    const statusFilter = document.getElementById('filterStatus').value;
    const searchTerm = document.getElementById('searchForecast').value.toLowerCase();
    const rows = document.querySelectorAll('#forecastTable tbody .forecast-row');
    
    let criticalCount = 0;
    let warningCount = 0;
    
    rows.forEach(row => {
        const status = row.getAttribute('data-status');
        const itemText = row.textContent.toLowerCase();
        
        const statusMatch = statusFilter === 'all' || status === statusFilter;
        const searchMatch = searchTerm === '' || itemText.includes(searchTerm);
        
        if (statusMatch && searchMatch) {
            row.style.display = '';
            if (status === 'critical') criticalCount++;
            if (status === 'warning') warningCount++;
        } else {
            row.style.display = 'none';
        }
    });
    
    // Update counters
    document.getElementById('criticalCount').textContent = criticalCount;
    document.getElementById('warningCount').textContent = warningCount;
}

function resetForecastFilters() {
    document.getElementById('filterStatus').value = 'all';
    document.getElementById('searchForecast').value = '';
    filterForecastTable();
}

// NEW DELIVERY MODAL FUNCTIONS
function openDeliveryModal(poId, supplierName) {
    document.getElementById('modalPOId').value = poId;
    document.getElementById('modalPONumber').textContent = poId;
    document.getElementById('modalSupplierName').textContent = supplierName;
    
    // Set form action with the correct PO ID
    const form = document.getElementById('deliveryForm');
    form.action = `/dashboard/inventory/mark-delivered/${poId}/`;
    
    // Set today's date as default
    const today = new Date().toISOString().split('T')[0];
    document.getElementById('deliveryDate').value = today;
    
    // Add form submit handler
    form.onsubmit = function(e) {
        e.preventDefault();
        const formData = new FormData(form);
        
        fetch(form.action, {
            method: 'POST',
            body: formData,
            headers: {
                'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]').value,
            }
        })
        .then(response => {
            if (response.ok) {
                alert('Delivery marked successfully!');
                closeDeliveryModal();
                // Force reload the entire page
                window.location.reload();
            } else {
                alert('Error marking as delivered');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('An error occurred. Please try again.');
        });
    };
    
    document.getElementById('deliveryModal').style.display = 'block';
}

// NEW: Handle delivery form submission with AJAX
function handleDeliveryFormSubmit(e) {
    e.preventDefault();
    
    const form = e.target;
    const submitBtn = form.querySelector('button[type="submit"]');
    
    // Show loading state
    if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Processing...';
    }
    
    // Create FormData object
    const formData = new FormData(form);
    
    // Send AJAX request
    fetch(form.action, {
        method: 'POST',
        body: formData,
        headers: {
            'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]').value,
            'X-Requested-With': 'XMLHttpRequest'
        }
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            // Show success message
            alert(data.message || 'Delivery marked successfully!');
            
            // Close modal
            closeDeliveryModal();
            
            // Reload the page to refresh data
            setTimeout(() => {
                window.location.reload();
            }, 500);
            
            // Alternative: Navigate to incoming deliveries section
            // const incomingLink = document.querySelector('[data-page="incoming-deliveries"]');
            // if (incomingLink) incomingLink.click();
        } else {
            // Show error
            alert(data.error || 'Error marking as delivered');
            
            // Re-enable button
            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.innerHTML = 'Mark as Delivered';
            }
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('An error occurred. Please try again.');
        
        // Re-enable button
        if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.innerHTML = 'Mark as Delivered';
        }
    });
}

// Export functions that need to be globally available
window.openDeliveryModal = openDeliveryModal;
window.closeDeliveryModal = closeDeliveryModal;
window.openReceivingForm = openReceivingForm;
window.closeReceivingForm = closeReceivingForm;
window.viewReceivingReport = viewReceivingReport;
window.openOverride = openOverride;
window.closeOverride = closeOverride;
window.filterForecastTable = filterForecastTable;
window.resetForecastFilters = resetForecastFilters;
window.initRequisitionForm = initRequisitionForm;
window.selectRequisitionItem = selectRequisitionItem;
window.showRequisitionItemSelection = showRequisitionItemSelection;
window.updateRequisitionItemCost = updateRequisitionItemCost;
window.updateRequisitionGrandTotal = updateRequisitionGrandTotal;
window.filterRequisitionItemsTable = filterRequisitionItemsTable;
window.addAnotherItemFromSupplier = addAnotherItemFromSupplier;