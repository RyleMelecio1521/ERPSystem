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
            const reqId = this.value;
            if (reqId) {
                fetchRequisitionItems(reqId);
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
            const requisitionId = document.getElementById('requisitionSelect').value;
            if (!requisitionId) {
                e.preventDefault();
                alert('Please select an approved requisition');
                return false;
            }
        });
    }
});

// Fetch requisition items via AJAX
function fetchRequisitionItems(requisitionId) {
    // Show loading state
    document.getElementById('orderSummary').innerHTML = '<div class="empty">Loading items...</div>';
    
    fetch(`/api/get_requisition_items/?req_id=${requisitionId}`, {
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

// Populate order summary with requisition items
function populateOrderSummary(data) {
    const summary = document.getElementById('orderSummary');
    let totalAmount = 0;
    let totalQuantity = 0;
    
    if (!data.items || data.items.length === 0) {
        summary.innerHTML = '<div class="empty">No items found in this requisition.</div>';
        document.getElementById('totalAmount').textContent = '$0.00';
        return;
    }

    let html = `
        <div class="summary-header" style="display: grid; grid-template-columns: 2fr 1fr 1fr 1fr; gap: 10px; padding: 10px; background: #f8f9fa; font-weight: bold; border-radius: 4px; margin-bottom: 10px;">
            <div>Item Name</div>
            <div style="text-align: center;">Quantity</div>
            <div style="text-align: center;">Unit Cost</div>
            <div style="text-align: right;">Total Cost</div>
        </div>
        <div class="summary-items-list">
    `;

    data.items.forEach(function(item) {
        const quantity = item.quantity_requested || 0;
        const unitCost = parseFloat(item.unit_cost) || 0;
        const itemTotal = quantity * unitCost;
        
        totalAmount += itemTotal;
        totalQuantity += quantity;

        html += `
            <div class="summary-item" style="display: grid; grid-template-columns: 2fr 1fr 1fr 1fr; gap: 10px; align-items: center;">
                <div style="font-weight: 500;">${item.item.name}</div>
                <div style="text-align: center;">${quantity} ${item.item.unit || 'units'}</div>
                <div style="text-align: center;">$${unitCost.toFixed(2)}</div>
                <div style="text-align: right; font-weight: 600;">$${itemTotal.toFixed(2)}</div>
            </div>
        `;
    });

    html += `
        </div>
        <div style="margin-top: 20px; padding: 15px; background: #e8f4fd; border-radius: 4px;">
            <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
                <strong>Total Quantity:</strong>
                <strong>${totalQuantity} units</strong>
            </div>
            <div style="display: flex; justify-content: space-between;">
                <strong>Total Items:</strong>
                <strong>${data.items.length} items</strong>
            </div>
        </div>
    `;

    summary.innerHTML = html;
    document.getElementById('totalAmount').textContent = '$' + totalAmount.toFixed(2);
}

// Reset order summary
function resetOrderSummary() {
    document.getElementById('orderSummary').innerHTML = '<div class="empty">Select a requisition to see items.</div>';
    document.getElementById('totalAmount').textContent = '$0.00';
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