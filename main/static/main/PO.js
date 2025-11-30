document.addEventListener("DOMContentLoaded", () => {
    // Page navigation
    const links = document.querySelectorAll(".sidebar a");
    const pages = document.querySelectorAll(".page");

    links.forEach(link => {
        link.addEventListener("click", e => {
            e.preventDefault();

            // Remove active class from all links
            links.forEach(l => l.classList.remove("active"));

            // Hide all sections
            pages.forEach(p => p.classList.remove("active"));

            // Add active class to clicked link
            link.classList.add("active");

            // Show selected section
            const target = link.getAttribute("data-page");
            document.getElementById(target).classList.add("active");
        });
    });

    // Handle requisition selection to populate order summary
    const requisitionSelect = document.getElementById('requisitionSelect');
    if (requisitionSelect) {
        requisitionSelect.addEventListener('change', function() {
            updateSelectedRequisitions();
            const selectedReqs = Array.from(this.selectedOptions).map(opt => opt.value);
            if (selectedReqs.length > 0) {
                fetchRequisitionItems(selectedReqs);
            } else {
                resetOrderSummary();
            }
        });
    }

    // Save as Draft button
    const saveDraftBtn = document.getElementById('saveDraft');
    if (saveDraftBtn) {
        saveDraftBtn.addEventListener('click', function(e) {
            e.preventDefault();
            saveAsDraft();
        });
    }

    // Form submission
    const purchaseOrderForm = document.getElementById('purchaseOrderForm');
    if (purchaseOrderForm) {
        purchaseOrderForm.addEventListener('submit', function(e) {
            // Add any final validation here
            const requisitionSelect = document.getElementById('requisitionSelect');
            const selectedReqs = Array.from(requisitionSelect.selectedOptions).map(opt => opt.value);
            if (selectedReqs.length === 0) {
                e.preventDefault();
                alert('Please select at least one approved requisition');
                return false;
            }
        });
    }
});

// Update selected requisitions display
function updateSelectedRequisitions() {
    const requisitionSelect = document.getElementById('requisitionSelect');
    const selectedReqsContainer = document.getElementById('selectedRequisitions');
    const selectedReqsList = document.getElementById('selectedReqsList');
    
    const selectedReqs = Array.from(requisitionSelect.selectedOptions);
    
    if (selectedReqs.length > 0) {
        selectedReqsContainer.style.display = 'block';
        selectedReqsList.innerHTML = selectedReqs.map(opt => 
            `<div style="padding: 4px 8px; background: #e8f4fd; margin: 2px 0; border-radius: 4px;">${opt.text}</div>`
        ).join('');
    } else {
        selectedReqsContainer.style.display = 'none';
    }
}

// Fetch requisition items via AJAX for multiple requisitions
function fetchRequisitionItems(requisitionIds) {
    // Show loading state
    document.getElementById('orderSummary').innerHTML = '<div class="empty">Loading items from selected requisitions...</div>';
    
    // Convert array to comma-separated string for URL
    const reqIdsParam = requisitionIds.join(',');
    
    fetch(`/api/get_requisition_items/?req_ids=${reqIdsParam}`, {
        headers: { 
            'X-Requested-With': 'XMLHttpRequest',
            'X-CSRFToken': getCookie('csrftoken')
        }
    })
    .then(response => {
        if (!response.ok) {
            throw new Error('Network response was not ok');
        }
        return response.json();
    })
    .then(data => {
        if (data.error) {
            throw new Error(data.error);
        }
        populateOrderSummary(data);
    })
    .catch(error => {
        console.error('Error fetching requisition items:', error);
        document.getElementById('orderSummary').innerHTML = 
            `<div class="empty" style="color: #e74c3c;">Error loading items: ${error.message}</div>`;
        document.getElementById('totalAmount').textContent = '$0.00';
    });
}

// Populate order summary with requisition items grouped by supplier
function populateOrderSummary(data) {
    const summary = document.getElementById('orderSummary');
    let totalAmount = 0;
    
    if (!data.supplier_groups || Object.keys(data.supplier_groups).length === 0) {
        summary.innerHTML = '<div class="empty">No items found or no suppliers available for these items.</div>';
        document.getElementById('totalAmount').textContent = '$0.00';
        return;
    }

    let html = '';

    // Add requisition summary
    html += `
        <div style="margin-bottom: 20px; padding: 15px; background: #f8f9fa; border-radius: 4px;">
            <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
                <strong>Selected Requisitions:</strong>
                <strong>${data.requisitions_count || 1} requisitions</strong>
            </div>
            <div style="display: flex; justify-content: space-between;">
                <strong>Total Items:</strong>
                <strong>${data.total_items || 0} items</strong>
            </div>
        </div>
    `;

    // Iterate through each supplier group
    Object.entries(data.supplier_groups).forEach(([supplierId, supplierData]) => {
        const supplier = supplierData.supplier;
        const items = supplierData.items;
        let supplierTotal = 0;

        html += `
            <div class="supplier-group" style="margin-bottom: 25px; padding: 15px; border: 1px solid #e0e0e0; border-radius: 8px; background: #fafafa;">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 15px; padding-bottom: 10px; border-bottom: 2px solid #3498db;">
                    <h4 style="margin: 0; color: #2c3e50;">${supplier.name}</h4>
                    <div style="font-weight: bold; color: #27ae60;">Supplier Total: $<span class="supplier-total">0.00</span></div>
                </div>
                <div class="supplier-items">
                    <div style="display: grid; grid-template-columns: 2fr 1fr 1fr 1fr 1fr; gap: 10px; padding: 10px; background: #f8f9fa; font-weight: bold; border-radius: 4px; margin-bottom: 10px;">
                        <div>Item Name</div>
                        <div style="text-align: center;">Requisition</div>
                        <div style="text-align: center;">Quantity</div>
                        <div style="text-align: center;">Unit Cost</div>
                        <div style="text-align: right;">Total Cost</div>
                    </div>
        `;

        items.forEach(function(item) {
            const quantity = item.quantity_requested || 0;
            const unitCost = parseFloat(item.unit_cost) || 0;
            const itemTotal = quantity * unitCost;
            supplierTotal += itemTotal;

            html += `
                <div class="supplier-item" style="display: grid; grid-template-columns: 2fr 1fr 1fr 1fr 1fr; gap: 10px; align-items: center; padding: 8px; border-bottom: 1px solid #eee;">
                    <div style="font-weight: 500;">${item.item.name}</div>
                    <div style="text-align: center; font-size: 12px; color: #666;">Req #${item.requisition_id}</div>
                    <div style="text-align: center;">${quantity} ${item.item.unit || 'units'}</div>
                    <div style="text-align: center;">$${unitCost.toFixed(2)}</div>
                    <div style="text-align: right; font-weight: 600;">$${itemTotal.toFixed(2)}</div>
                </div>
            `;
        });

        // Update supplier total in the HTML
        html = html.replace('$<span class="supplier-total">0.00</span>', `$${supplierTotal.toFixed(2)}`);
        totalAmount += supplierTotal;

        html += `
                </div>
                <div style="margin-top: 10px; font-size: 12px; color: #666;">
                    <strong>Contact:</strong> ${supplier.contact_person || 'N/A'} | ${supplier.email || 'N/A'} | ${supplier.phone_number || 'N/A'}
                </div>
            </div>
        `;
    });

    // Add summary statistics
    html += `
        <div style="margin-top: 20px; padding: 15px; background: #e8f4fd; border-radius: 4px;">
            <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
                <strong>Total Suppliers:</strong>
                <strong>${Object.keys(data.supplier_groups).length} suppliers</strong>
            </div>
            <div style="display: flex; justify-content: space-between;">
                <strong>Purchase Orders to Create:</strong>
                <strong>${Object.keys(data.supplier_groups).length} POs</strong>
            </div>
        </div>
    `;

    summary.innerHTML = html;
    document.getElementById('totalAmount').textContent = '$' + totalAmount.toFixed(2);
}

// Reset order summary
function resetOrderSummary() {
    document.getElementById('orderSummary').innerHTML = '<div class="empty">Select requisitions to see items grouped by supplier.</div>';
    document.getElementById('totalAmount').textContent = '$0.00';
    document.getElementById('selectedRequisitions').style.display = 'none';
}

// Save as draft functionality
function saveAsDraft() {
    const form = document.getElementById('purchaseOrderForm');
    const formData = new FormData(form);
    
    // Add draft flag
    formData.append('is_draft', 'true');
    
    fetch(form.action, {
        method: 'POST',
        body: formData,
        headers: {
            'X-CSRFToken': getCookie('csrftoken')
        }
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            alert('Purchase Order saved as draft successfully!');
            window.location.href = data.redirect_url || '/dashboard/purchase-orders/';
        } else {
            alert('Error saving draft: ' + (data.error || 'Unknown error'));
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('Error saving draft');
    });
}

// Utility function to get CSRF token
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