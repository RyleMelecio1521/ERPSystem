document.addEventListener("DOMContentLoaded", () => {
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

  // "Add Employee" button navigates to Manage Users
  const addEmployeeBtn = document.querySelector(".btn-primary");
  if (addEmployeeBtn) {
    addEmployeeBtn.addEventListener("click", (e) => {
      e.preventDefault();
      // Simulate clicking the Manage Users link
      const manageUsersLink = document.querySelector('[data-page="manage-users"]');
      manageUsersLink.click();
    });
  }

  // set role bar widths from data-percent attributes
  const roleBars = document.querySelectorAll('.role-bar[data-percent]');
  roleBars.forEach(bar => {
    const p = parseInt(bar.getAttribute('data-percent') || '0', 10);
    bar.style.width = Math.min(Math.max(p, 0), 100) + '%';
  });

  // Initialize approvals filtering
  initApprovalsFilter();
});

// Pending Approvals Filtering
function initApprovalsFilter() {
    const filterTabs = document.querySelectorAll('.filter-tab');
    const approvalSections = document.querySelectorAll('.approval-section');
    
    filterTabs.forEach(tab => {
        tab.addEventListener('click', () => {
            // Remove active class from all tabs
            filterTabs.forEach(t => t.classList.remove('active'));
            
            // Add active class to clicked tab
            tab.classList.add('active');
            
            const filter = tab.getAttribute('data-filter');
            
            // Hide all sections
            approvalSections.forEach(section => {
                section.classList.remove('active');
            });
      
      // Show selected section
      if (filter === 'all') {
        document.querySelector('[data-section="all"]').classList.add('active');
      } else {
        document.querySelector(`[data-section="${filter}"]`).classList.add('active');
      }
      
      // Copy content to individual sections for filtering
      // IMPORTANT: Make sure forms keep their action attributes when copied
      if (filter !== 'all') {
        const allSection = document.querySelector('[data-section="all"]');
        const targetSection = document.querySelector(`[data-section="${filter}"]`);
            if (targetSection) {
                targetSection.classList.add('active');
            }
        
        if (allSection && targetSection) {
          const categoryContent = allSection.querySelector(`.approval-category:nth-child(${getCategoryIndex(filter)})`);
          if (categoryContent) {
            targetSection.innerHTML = categoryContent.outerHTML;
          }
        }
      }
    });
  });
}

function getCategoryIndex(filter) {
  const filterMap = {
    'items': 1,
    'requisitions': 2,
    'overrides': 3,
    'purchase_orders': 4,
    'receiving_approvals': 5,  // NEW
    'return_slip_approvals': 6  // NEW
  };
  return filterMap[filter] || 1;
}

// PO Details Modal Functions
function viewPODetails(poId) {
    console.log('Loading details for PO:', poId);
    
    // Show modal with loading state
    const modal = document.getElementById('poDetailsModal');
    const modalContent = document.getElementById('poModalContent');
    
    modal.style.display = 'block';
    modalContent.innerHTML = `
        <div style="text-align: center; padding: 40px;">
            <i class="fas fa-spinner fa-spin" style="font-size: 24px; color: #3498db;"></i>
            <p>Loading purchase order details...</p>
        </div>
    `;
    
    // Load PO details via AJAX
    fetch(`/api/po-details/${poId}/`)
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
            displayPODetails(data);
        })
        .catch(error => {
            console.error('Error loading PO details:', error);
            modalContent.innerHTML = `
                <div style="text-align: center; padding: 40px; color: #e74c3c;">
                    <i class="fas fa-exclamation-triangle" style="font-size: 48px; margin-bottom: 16px;"></i>
                    <h3>Error Loading Details</h3>
                    <p>${error.message}</p>
                    <button onclick="closePOModal()" class="btn btn-primary" style="margin-top: 16px;">Close</button>
                </div>
            `;
        });
}

function displayPODetails(data) {
    const modalContent = document.getElementById('poModalContent');
    const modalTitle = document.getElementById('modalTitle');
    
    modalTitle.textContent = `PO #${data.po_id} - ${data.supplier.name}`;
    
    // Format the details in an invoice-like layout
    modalContent.innerHTML = `
        <div style="background: white; border-radius: 8px; overflow: hidden;">
            <!-- Header -->
            <div style="background: linear-gradient(135deg, #040405ff 0%, #141414ff 100%); color: white; padding: 20px;">
                <div style="display: flex; justify-content: space-between; align-items: flex-start;">
                    <div>
                        <h1 style="margin: 0 0 10px 0; font-size: 24px;">PURCHASE ORDER</h1>
                        <p style="margin: 0; opacity: 0.9;">PO #${data.po_id}</p>
                    </div>
                    <div style="text-align: right;">
                        <p style="margin: 0 0 5px 0; opacity: 0.9;">Date: ${new Date(data.created_at).toLocaleDateString()}</p>
                        <p style="margin: 0; opacity: 0.9;">Status: <span class="status ${data.status.toLowerCase()}">${data.status}</span></p>
                    </div>
                </div>
            </div>
            
            <!-- Company and Supplier Info -->
            <div style="padding: 20px; border-bottom: 1px solid #eee;">
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 20px;">
                    <div>
                        <h3 style="margin: 0 0 10px 0; color: #2c3e50;">From</h3>
                        <p style="margin: 0 0 5px 0; font-weight: 600;">SOLERA Company</p>
                        <p style="margin: 0 0 5px 0; color: #666;">${data.branch.name}</p>
                        <p style="margin: 0; color: #666;">${data.branch.location || 'Main Office'}</p>
                    </div>
                    <div>
                        <h3 style="margin: 0 0 10px 0; color: #2c3e50;">Supplier</h3>
                        <p style="margin: 0 0 5px 0; font-weight: 600;">${data.supplier.name}</p>
                        <p style="margin: 0 0 5px 0; color: #666;">${data.supplier.contact_person || 'Contact: N/A'}</p>
                        <p style="margin: 0 0 5px 0; color: #666;">${data.supplier.email || 'Email: N/A'}</p>
                        <p style="margin: 0; color: #666;">${data.supplier.phone_number || 'Phone: N/A'}</p>
                    </div>
                </div>
            </div>
            
            <!-- PO Details -->
            <div style="padding: 20px; border-bottom: 1px solid #eee;">
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 20px;">
                    <div>
                        <h4 style="margin: 0 0 10px 0; color: #2c3e50;">Order Information</h4>
                        <p style="margin: 0 0 8px 0;"><strong>Created By:</strong> ${data.created_by.first_name} ${data.created_by.last_name}</p>
                        ${data.requisition ? `<p style="margin: 0 0 8px 0;"><strong>Requisition:</strong> #${data.requisition.requisition_id}</p>` : ''}
                        ${data.expected_delivery_date ? `<p style="margin: 0 0 8px 0;"><strong>Expected Delivery:</strong> ${data.expected_delivery_date}</p>` : ''}
                    </div>
                    <div>
                        <h4 style="margin: 0 0 10px 0; color: #2c3e50;">Shipping & Payment</h4>
                        ${data.shipping_method ? `<p style="margin: 0 0 8px 0;"><strong>Shipping Method:</strong> ${data.shipping_method}</p>` : ''}
                        ${data.payment_terms ? `<p style="margin: 0 0 8px 0;"><strong>Payment Terms:</strong> ${data.payment_terms}</p>` : ''}
                        ${data.delivery_address ? `<p style="margin: 0 0 8px 0;"><strong>Delivery Address:</strong> ${data.delivery_address}</p>` : ''}
                    </div>
                </div>
            </div>
            
            <!-- Items Table -->
            <div style="padding: 20px;">
                <h4 style="margin: 0 0 15px 0; color: #2c3e50;">Order Items</h4>
                <div style="overflow-x: auto;">
                    <table style="width: 100%; border-collapse: collapse;">
                        <thead>
                            <tr style="background: #f8f9fa;">
                                <th style="padding: 12px; text-align: left; border-bottom: 2px solid #dee2e6;">Item</th>
                                <th style="padding: 12px; text-align: center; border-bottom: 2px solid #dee2e6;">Quantity</th>
                                <th style="padding: 12px; text-align: right; border-bottom: 2px solid #dee2e6;">Unit Cost</th>
                                <th style="padding: 12px; text-align: right; border-bottom: 2px solid #dee2e6;">Total Cost</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${data.items.map(item => `
                                <tr>
                                    <td style="padding: 12px; border-bottom: 1px solid #eee;">
                                        <div>
                                            <strong>${item.item.name}</strong>
                                            ${item.item.description ? `<br><small style="color: #666;">${item.item.description}</small>` : ''}
                                        </div>
                                    </td>
                                    <td style="padding: 12px; text-align: center; border-bottom: 1px solid #eee;">${item.quantity_ordered} ${item.item.unit || 'units'}</td>
                                    <td style="padding: 12px; text-align: right; border-bottom: 1px solid #eee;">₱${parseFloat(item.unit_cost).toFixed(2)}</td>
                                    <td style="padding: 12px; text-align: right; border-bottom: 1px solid #eee;">₱${parseFloat(item.total_cost).toFixed(2)}</td>
                                </tr>
                            `).join('')}
                        </tbody>
                        <tfoot>
                            <tr>
                                <td colspan="3" style="padding: 12px; text-align: right; font-weight: bold; border-top: 2px solid #dee2e6;">Total Amount:</td>
                                <td style="padding: 12px; text-align: right; font-weight: bold; font-size: 18px; color: #27ae60; border-top: 2px solid #dee2e6;">
                                    ₱${parseFloat(data.total_amount).toFixed(2)}
                                </td>
                            </tr>
                        </tfoot>
                    </table>
                </div>
            </div>
            
            <!-- Notes -->
            ${data.po_notes ? `
            <div style="padding: 20px; background: #f8f9fa; border-top: 1px solid #dee2e6;">
                <h4 style="margin: 0 0 10px 0; color: #2c3e50;">Notes</h4>
                <p style="margin: 0; color: #666;">${data.po_notes}</p>
            </div>
            ` : ''}
        </div>
    `;
}

function closePOModal() {
    const modal = document.getElementById('poDetailsModal');
    modal.style.display = 'none';
}

// Receiving and Return Slip Modal Functions
function viewReceivingDetails(inspectionId) {
    console.log('Loading details for Receiving Inspection:', inspectionId);
    
    // Show modal with loading state
    const modal = document.getElementById('receivingDetailsModal');
    const modalContent = document.getElementById('receivingModalContent');
    
    modal.style.display = 'block';
    modalContent.innerHTML = `
        <div style="text-align: center; padding: 40px;">
            <i class="fas fa-spinner fa-spin" style="font-size: 24px; color: #3498db;"></i>
            <p>Loading receiving inspection details...</p>
        </div>
    `;
    
    // Load receiving details via AJAX
    fetch(`/api/receiving-details/${inspectionId}/`)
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
            displayReceivingDetails(data);
        })
        .catch(error => {
            console.error('Error loading receiving details:', error);
            modalContent.innerHTML = `
                <div style="text-align: center; padding: 40px; color: #e74c3c;">
                    <i class="fas fa-exclamation-triangle" style="font-size: 48px; margin-bottom: 16px;"></i>
                    <h3>Error Loading Details</h3>
                    <p>${error.message}</p>
                    <button onclick="closeReceivingModal()" class="btn btn-primary" style="margin-top: 16px;">Close</button>
                </div>
            `;
        });
}

function viewReturnSlipDetails(returnSlipId) {
    console.log('Loading details for Return Slip:', returnSlipId);
    
    // Show modal with loading state
    const modal = document.getElementById('returnSlipDetailsModal');
    const modalContent = document.getElementById('returnSlipModalContent');
    
    modal.style.display = 'block';
    modalContent.innerHTML = `
        <div style="text-align: center; padding: 40px;">
            <i class="fas fa-spinner fa-spin" style="font-size: 24px; color: #3498db;"></i>
            <p>Loading return slip details...</p>
        </div>
    `;
    
    // Load return slip details via AJAX
    fetch(`/api/return-slip-details/${returnSlipId}/`)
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
            displayReturnSlipDetails(data);
        })
        .catch(error => {
            console.error('Error loading return slip details:', error);
            modalContent.innerHTML = `
                <div style="text-align: center; padding: 40px; color: #e74c3c;">
                    <i class="fas fa-exclamation-triangle" style="font-size: 48px; margin-bottom: 16px;"></i>
                    <h3>Error Loading Details</h3>
                    <p>${error.message}</p>
                    <button onclick="closeReturnSlipModal()" class="btn btn-primary" style="margin-top: 16px;">Close</button>
                </div>
            `;
        });
}

function displayReceivingDetails(data) {
    const modalContent = document.getElementById('receivingModalContent');
    const modalTitle = document.getElementById('receivingModalTitle');
    
    modalTitle.textContent = `Receiving Inspection #${data.inspection_id} - PO #${data.purchase_order.po_id}`;
    
    // Format the receiving inspection details
    modalContent.innerHTML = `
        <div style="background: white; border-radius: 8px; overflow: hidden;">
            <!-- Header -->
            <div style="background: linear-gradient(135deg, #000000 0%, #464646 100%); color: white; padding: 20px;">
                <div style="display: flex; justify-content: space-between; align-items: flex-start;">
                    <div>
                        <h1 style="margin: 0 0 10px 0; font-size: 24px;">RECEIVING INSPECTION</h1>
                        <p style="margin: 0; opacity: 0.9;">Inspection #${data.inspection_id}</p>
                    </div>
                    <div style="text-align: right;">
                        <p style="margin: 0 0 5px 0; opacity: 0.9;">Date: ${new Date(data.inspected_date).toLocaleDateString()}</p>
                        <p style="margin: 0; opacity: 0.9;">Status: <span class="status ${data.status.toLowerCase()}">${data.status}</span></p>
                    </div>
                </div>
            </div>
            
            <!-- Inspection Details -->
            <div style="padding: 20px; border-bottom: 1px solid #eee;">
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 20px;">
                    <div>
                        <h3 style="margin: 0 0 10px 0; color: #2c3e50;">Order Information</h3>
                        <p style="margin: 0 0 8px 0;"><strong>PO #:</strong> ${data.purchase_order.po_id}</p>
                        <p style="margin: 0 0 8px 0;"><strong>Supplier:</strong> ${data.purchase_order.supplier.name}</p>
                        <p style="margin: 0 0 8px 0;"><strong>Branch:</strong> ${data.purchase_order.branch.name}</p>
                    </div>
                    <div>
                        <h3 style="margin: 0 0 10px 0; color: #2c3e50;">Inspection Details</h3>
                        <p style="margin: 0 0 8px 0;"><strong>Inspected By:</strong> ${data.inspected_by.first_name} ${data.inspected_by.last_name}</p>
                        <p style="margin: 0 0 8px 0;"><strong>Total Items:</strong> ${data.items.length}</p>
                    </div>
                </div>
            </div>
            
            <!-- Items Table -->
            <div style="padding: 20px;">
                <h4 style="margin: 0 0 15px 0; color: #2c3e50;">Inspection Items</h4>
                <div style="overflow-x: auto;">
                    <table style="width: 100%; border-collapse: collapse;">
                        <thead>
                            <tr style="background: #f8f9fa;">
                                <th style="padding: 12px; text-align: left; border-bottom: 2px solid #dee2e6;">Item</th>
                                <th style="padding: 12px; text-align: center; border-bottom: 2px solid #dee2e6;">Ordered Qty</th>
                                <th style="padding: 12px; text-align: center; border-bottom: 2px solid #dee2e6;">Delivered Qty</th>
                                <th style="padding: 12px; text-align: center; border-bottom: 2px solid #dee2e6;">Accepted Qty</th>
                                <th style="padding: 12px; text-align: center; border-bottom: 2px solid #dee2e6;">Returned Qty</th>
                                <th style="padding: 12px; text-align: center; border-bottom: 2px solid #dee2e6;">Status</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${data.items.map(item => `
                                <tr>
                                    <td style="padding: 12px; border-bottom: 1px solid #eee;">
                                        <div>
                                            <strong>${item.item_name}</strong>
                                        </div>
                                    </td>
                                    <td style="padding: 12px; text-align: center; border-bottom: 1px solid #eee;">${item.ordered_quantity}</td>
                                    <td style="padding: 12px; text-align: center; border-bottom: 1px solid #eee;">${item.delivered_quantity}</td>
                                    <td style="padding: 12px; text-align: center; border-bottom: 1px solid #eee;">
                                        <span style="color: ${item.accepted_quantity > 0 ? '#27ae60' : '#666'}">${item.accepted_quantity}</span>
                                    </td>
                                    <td style="padding: 12px; text-align: center; border-bottom: 1px solid #eee;">
                                        <span style="color: ${item.returned_quantity > 0 ? '#e74c3c' : '#666'}">${item.returned_quantity}</span>
                                    </td>
                                    <td style="padding: 12px; text-align: center; border-bottom: 1px solid #eee;">
                                        <span class="status ${item.status}">${item.status}</span>
                                    </td>
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                </div>
            </div>
            
            <!-- Notes -->
            ${data.notes ? `
            <div style="padding: 20px; background: #f8f9fa; border-top: 1px solid #dee2e6;">
                <h4 style="margin: 0 0 10px 0; color: #2c3e50;">Inspection Notes</h4>
                <p style="margin: 0; color: #666;">${data.notes}</p>
            </div>
            ` : ''}
        </div>
    `;
}

function displayReturnSlipDetails(data) {
    const modalContent = document.getElementById('returnSlipModalContent');
    const modalTitle = document.getElementById('returnSlipModalTitle');
    
    modalTitle.textContent = `Return Slip #${data.return_slip_number} - PO #${data.purchase_order.po_id}`;
    
    // Format the return slip details
    modalContent.innerHTML = `
        <div style="background: white; border-radius: 8px; overflow: hidden;">
            <!-- Header -->
            <div style="background: linear-gradient(135deg, #000000 0%, #464646 100%); color: white; padding: 20px;">
                <div style="display: flex; justify-content: space-between; align-items: flex-start;">
                    <div>
                        <h1 style="margin: 0 0 10px 0; font-size: 24px;">RETURN SLIP</h1>
                        <p style="margin: 0; opacity: 0.9;">Return #${data.return_slip_number}</p>
                    </div>
                    <div style="text-align: right;">
                        <p style="margin: 0 0 5px 0; opacity: 0.9;">Date: ${new Date(data.created_date).toLocaleDateString()}</p>
                        <p style="margin: 0; opacity: 0.9;">Status: <span class="status ${data.status.toLowerCase()}">${data.status}</span></p>
                    </div>
                </div>
            </div>
            
            <!-- Return Details -->
            <div style="padding: 20px; border-bottom: 1px solid #eee;">
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 20px;">
                    <div>
                        <h3 style="margin: 0 0 10px 0; color: #2c3e50;">Order Information</h3>
                        <p style="margin: 0 0 8px 0;"><strong>PO #:</strong> ${data.purchase_order.po_id}</p>
                        <p style="margin: 0 0 8px 0;"><strong>Supplier:</strong> ${data.purchase_order.supplier.name}</p>
                        <p style="margin: 0 0 8px 0;"><strong>Branch:</strong> ${data.purchase_order.branch.name}</p>
                    </div>
                    <div>
                        <h3 style="margin: 0 0 10px 0; color: #2c3e50;">Return Details</h3>
                        <p style="margin: 0 0 8px 0;"><strong>Created By:</strong> ${data.created_by.first_name} ${data.created_by.last_name}</p>
                        <p style="margin: 0 0 8px 0;"><strong>Total Items:</strong> ${data.items.length}</p>
                    </div>
                </div>
            </div>
            
            <!-- Return Reason -->
            ${data.reason ? `
            <div style="padding: 20px; border-bottom: 1px solid #eee;">
                <h4 style="margin: 0 0 10px 0; color: #2c3e50;">Return Reason</h4>
                <p style="margin: 0; color: #666;">${data.reason}</p>
            </div>
            ` : ''}
            
            <!-- Items Table -->
            <div style="padding: 20px;">
                <h4 style="margin: 0 0 15px 0; color: #2c3e50;">Return Items</h4>
                <div style="overflow-x: auto;">
                    <table style="width: 100%; border-collapse: collapse;">
                        <thead>
                            <tr style="background: #f8f9fa;">
                                <th style="padding: 12px; text-align: left; border-bottom: 2px solid #dee2e6;">Item</th>
                                <th style="padding: 12px; text-align: center; border-bottom: 2px solid #dee2e6;">Quantity</th>
                                <th style="padding: 12px; text-align: left; border-bottom: 2px solid #dee2e6;">Reason</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${data.items.map(item => `
                                <tr>
                                    <td style="padding: 12px; border-bottom: 1px solid #eee;">
                                        <div>
                                            <strong>${item.item_name}</strong>
                                        </div>
                                    </td>
                                    <td style="padding: 12px; text-align: center; border-bottom: 1px solid #eee;">${item.quantity}</td>
                                    <td style="padding: 12px; border-bottom: 1px solid #eee;">${item.reason}</td>
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    `;
}

function closeReceivingModal() {
    const modal = document.getElementById('receivingDetailsModal');
    modal.style.display = 'none';
}

function closeReturnSlipModal() {
    const modal = document.getElementById('returnSlipDetailsModal');
    modal.style.display = 'none';
}

// Close modals when clicking outside
window.onclick = function(event) {
    const poModal = document.getElementById('poDetailsModal');
    if (event.target === poModal) {
        closePOModal();
    }
    
    const receivingModal = document.getElementById('receivingDetailsModal');
    if (event.target === receivingModal) {
        closeReceivingModal();
    }
    
    const returnSlipModal = document.getElementById('returnSlipDetailsModal');
    if (event.target === returnSlipModal) {
        closeReturnSlipModal();
    }
}