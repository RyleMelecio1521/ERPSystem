// Supplier-items data (use json_script to ensure valid JSON)
const supplierItems = (function(){
  try{
    var el = document.getElementById('supplier_items_json');
    return el ? JSON.parse(el.textContent) : [];
  }catch(err){
    console.error('Failed to parse supplier_items JSON', err);
    return [];
  }
})();

const itemMap = {};

// Initialize item map from supplier items
supplierItems.forEach(si => {
  if (!itemMap[si.supplier_id]) itemMap[si.supplier_id] = [];
  itemMap[si.supplier_id].push({
    item_id: si.item_id,
    name: si.item__name,
    unit_cost: si.item__unit_cost,
    unit: si.item__unit,
    category: si.item__category__name
  });
});

// Add sample data for demo if no data exists
if (Object.keys(itemMap).length === 0) {
  console.warn('No supplier items found, using demo data');
  itemMap['1'] = [
    {item_id:1, name:"Light Bulb", unit_cost:5, unit:"pcs", category:"Electronics"},
    {item_id:2, name:"Paper A4", unit_cost:10, unit:"box", category:"Office"},
    {item_id:3, name:"Pen", unit_cost:1, unit:"pcs", category:"Office"},
    {item_id:4, name:"Bulb LED", unit_cost:8, unit:"pcs", category:"Electronics"}
  ];
  itemMap['2'] = [
    {item_id:5, name:"Screwdriver", unit_cost:15, unit:"pcs", category:"Tools"},
    {item_id:6, name:"Hammer", unit_cost:20, unit:"pcs", category:"Tools"}
  ];
}

// Set current date and initialize event listeners
document.addEventListener('DOMContentLoaded', function() {
  const now = new Date();
  const formattedDate = now.toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'long',
    day: 'numeric'
  });
  document.getElementById('date-requested').value = formattedDate;
  
  // Initialize supplier items for existing item boxes
  document.querySelectorAll('.item-box').forEach(box => {
    box.currentSupplierItems = [];
    box.filteredItems = [];
  });
  
  // Calculate total costs when quantity changes
  document.addEventListener('input', function(e) {
    if (e.target.classList.contains('quantity-input')) {
      calculateItemTotal(e.target);
      calculateGrandTotal();
    }
  });
  
  // Handle supplier selection from the searchable dropdown
  document.addEventListener('change', function(e) {
    if (e.target.classList.contains('supplier-id-hidden')) {
      const supplierId = e.target.value;
      const itemBox = e.target.closest('.item-box');
      loadSupplierItems(supplierId, itemBox);
    }
  });

  // Handle item selection from table
  document.addEventListener('click', function(e) {
    if (e.target.classList.contains('select-item-btn')) {
      const itemBox = e.target.closest('.item-box');
      const row = e.target.closest('tr');
      
      if (row) {
        const itemId = row.dataset.itemId;
        const itemName = row.dataset.itemName;
        const category = row.dataset.category;
        const unit = row.dataset.unit;
        const unitCost = row.dataset.unitCost;
        
        selectItem(itemBox, {
          item_id: itemId,
          name: itemName,
          category: category,
          unit: unit,
          unit_cost: unitCost
        });
      }
    }
    
    // Handle change item button
    if (e.target.classList.contains('change-item-btn')) {
      const itemBox = e.target.closest('.item-box');
      showItemTable(itemBox);
    }
    
    // Handle filter items button
    if (e.target.classList.contains('filter-items-btn')) {
      const itemBox = e.target.closest('.item-box');
      filterItemsTable(itemBox);
    }
    
    // Handle "Add Another Item" button in table view
    if (e.target.classList.contains('add-another-item-btn')) {
      const itemBox = e.target.closest('.item-box');
      addNewItemBoxFromSupplier(itemBox);
    }
    
    // Handle "Add Another Item" button in selected item view
    if (e.target.classList.contains('add-another-from-supplier-btn')) {
      const itemBox = e.target.closest('.item-box');
      addNewItemBoxFromSupplier(itemBox);
    }
  });

  // Handle Enter key in items search
  document.addEventListener('keypress', function(e) {
    if (e.target.classList.contains('items-search-input') && e.key === 'Enter') {
      const itemBox = e.target.closest('.item-box');
      filterItemsTable(itemBox);
    }
  });

  // Add new item box
  document.getElementById('addItem').addEventListener('click', function() {
    addNewItemBox();
  });
  
  // Remove item event listeners
  document.querySelectorAll('.remove-item').forEach(button => {
    button.addEventListener('click', function(e) {
      e.preventDefault();
      const itemsContainer = document.getElementById('reqItems');
      if (itemsContainer.querySelectorAll('.item-box').length > 1) {
        this.closest('.item-box').remove();
        calculateGrandTotal();
      } else {
        alert('You need at least one item in the requisition.');
      }
    });
  });
  
  // Form submission
  document.getElementById('requisitionForm')?.addEventListener('submit', function(e) {
  e.preventDefault();
  
  // Validate the form first
  if (!validateRequisitionForm()) {
    return;
  }

  // All good — show confirmation modal
  showSummaryModal();
});
  
  // Modal functionality
  const modal = document.getElementById('summaryModal');
  const closeBtn = modal.querySelector('.close');
  const editBtn = document.getElementById('editRequisition');
  const confirmBtn = document.getElementById('confirmSubmit');
  
  closeBtn.addEventListener('click', function() {
    modal.style.display = 'none';
  });
  
  editBtn.addEventListener('click', function() {
    modal.style.display = 'none';
  });
  
  if (confirmBtn) {
    confirmBtn.addEventListener('click', function handleConfirmClick() {
      // Prevent double clicks
      if (confirmBtn.dataset.submitted === '1') return;
      confirmBtn.dataset.submitted = '1';

      // Show loading state
      confirmBtn.textContent = 'Submitting...';
      confirmBtn.disabled = true;

      // Submit the form using form.submit() to bypass the JS submit handler
      const form = document.getElementById('requisitionForm');
      if (form) {
        // Optionally add a flag input to server-side if needed
        let hiddenFlag = form.querySelector('input[name="client_submit_flag"]');
        if (!hiddenFlag) {
          hiddenFlag = document.createElement('input');
          hiddenFlag.type = 'hidden';
          hiddenFlag.name = 'client_submit_flag';
          hiddenFlag.value = '1';
          form.appendChild(hiddenFlag);
        }

        // Use native submit (bypasses submit event listeners)
        form.submit();
      } else {
        // fallback: re-enable button and show error
        confirmBtn.disabled = false;
        confirmBtn.dataset.submitted = '0';
        confirmBtn.textContent = 'Confirm Submission';
        alert('Form not found; cannot submit.');
      }
    });
  }
  
  window.addEventListener('click', function(e) {
    if (e.target === modal) {
      modal.style.display = 'none';
    }
  });
  
  // Initialize supplier search for existing item boxes
  document.querySelectorAll('.item-box').forEach(box => {
    initializeSupplierSearch(box);
  });
});

// Helper function to add a new item box
function addNewItemBox() {
  const itemsContainer = document.getElementById('reqItems');
  const itemBoxes = itemsContainer.querySelectorAll('.item-box');
  const firstItemBox = itemBoxes[0];
  const newItemBox = firstItemBox.cloneNode(true);
  
  // Clear values
  newItemBox.querySelectorAll('input').forEach(input => {
    if (input.type !== 'hidden') {
      input.value = input.type === 'number' ? (input.name.includes('quantity') ? 1 : 0) : '';
    }
  });
  
  newItemBox.querySelectorAll('textarea').forEach(textarea => {
    textarea.value = '';
  });
  
  // Reset item table and details
  const itemsTableBody = newItemBox.querySelector('.items-table-body');
  if (itemsTableBody) itemsTableBody.innerHTML = '';
  
  const itemsTableContainer = newItemBox.querySelector('.items-table-container');
  if (itemsTableContainer) itemsTableContainer.style.display = 'none';
  
  const itemsNotSelected = newItemBox.querySelector('.items-not-selected');
  if (itemsNotSelected) itemsNotSelected.style.display = 'block';
  
  const selectedItemDetails = newItemBox.querySelector('.selected-item-details');
  if (selectedItemDetails) selectedItemDetails.style.display = 'none';
  
  const itemsSearchInput = newItemBox.querySelector('.items-search-input');
  if (itemsSearchInput) itemsSearchInput.value = '';
  
  // Hide "Add Another Item" button in table view
  const addAnotherBtn = newItemBox.querySelector('.add-another-item-btn');
  if (addAnotherBtn) addAnotherBtn.style.display = 'none';
  
  // Reset supplier search
  const supplierSearch = newItemBox.querySelector('.supplier-search');
  const supplierHidden = newItemBox.querySelector('.supplier-id-hidden');
  if (supplierSearch) supplierSearch.value = '';
  if (supplierHidden) supplierHidden.value = '';
  
  // Initialize supplier items for new box
  newItemBox.currentSupplierItems = [];
  newItemBox.filteredItems = [];
  
  // Update total cost
  newItemBox.querySelector('.total-cost').value = '0.00';
  
  itemsContainer.appendChild(newItemBox);
  
  // Add event listener to remove button
  newItemBox.querySelector('.remove-item').addEventListener('click', function(e) {
    e.preventDefault();
    if (itemsContainer.querySelectorAll('.item-box').length > 1) {
      this.closest('.item-box').remove();
      calculateGrandTotal();
    } else {
      alert('You need at least one item in the requisition.');
    }
  });
  
  // Re-initialize supplier search for the new item box
  initializeSupplierSearch(newItemBox);
  
  return newItemBox;
}

// Helper function to add new item box from existing supplier
function addNewItemBoxFromSupplier(sourceItemBox) {
  const supplierId = sourceItemBox.querySelector('.supplier-id-hidden').value;
  const supplierName = sourceItemBox.querySelector('.supplier-search').value;
  
  if (!supplierId) {
    alert('Please select a supplier first.');
    return;
  }
  
  const newItemBox = addNewItemBox();
  
  // Set the supplier information in the new box
  const supplierHidden = newItemBox.querySelector('.supplier-id-hidden');
  const supplierSearch = newItemBox.querySelector('.supplier-search');
  
  supplierHidden.value = supplierId;
  supplierSearch.value = supplierName;
  
  // Load items for this supplier
  loadSupplierItems(supplierId, newItemBox);
}

// Helper function to load items for a selected supplier and show table
function loadSupplierItems(supplierId, itemBox) {
  const itemsTableBody = itemBox.querySelector('.items-table-body');
  const itemsTableContainer = itemBox.querySelector('.items-table-container');
  const itemsNotSelected = itemBox.querySelector('.items-not-selected');
  const itemsNoResults = itemBox.querySelector('.items-no-results');
  const itemsSearchInput = itemBox.querySelector('.items-search-input');
  const addAnotherBtn = itemBox.querySelector('.add-another-item-btn');

  console.log('Loading items for supplier:', supplierId, 'Available items:', itemMap[supplierId]);

  // Clear previous values and reset search
  itemsTableBody.innerHTML = '';
  if (itemsSearchInput) itemsSearchInput.value = '';
  
  itemBox.currentSupplierItems = itemMap[supplierId] || [];
  itemBox.filteredItems = [...itemBox.currentSupplierItems];

  // Show items in table
  if (itemBox.currentSupplierItems.length > 0) {
    renderItemsTable(itemBox);
    itemsTableContainer.style.display = 'block';
    itemsNotSelected.style.display = 'none';
    if (itemsNoResults) itemsNoResults.style.display = 'none';
    
    // Show "Add Another Item" button
    if (addAnotherBtn) addAnotherBtn.style.display = 'inline-block';
  } else {
    itemsTableContainer.style.display = 'block';
    itemsNotSelected.style.display = 'none';
    if (itemsNoResults) itemsNoResults.style.display = 'block';
    
    // Hide "Add Another Item" button if no items
    if (addAnotherBtn) addAnotherBtn.style.display = 'none';
  }
}

// Helper function to render items in table
function renderItemsTable(itemBox) {
  const itemsTableBody = itemBox.querySelector('.items-table-body');
  const itemsNoResults = itemBox.querySelector('.items-no-results');
  
  itemsTableBody.innerHTML = '';
  
  if (itemBox.filteredItems.length > 0) {
    itemBox.filteredItems.forEach(item => {
      const row = document.createElement('tr');
      row.dataset.itemId = item.item_id;
      row.dataset.itemName = item.name;
      row.dataset.category = item.category;
      row.dataset.unit = item.unit;
      row.dataset.unitCost = item.unit_cost;
      
      row.innerHTML = `
        <td style="padding: 8px; border-bottom: 1px solid #e0e0e0;">${item.name}</td>
        <td style="padding: 8px; border-bottom: 1px solid #e0e0e0;">${item.category || '—'}</td>
        <td style="padding: 8px; border-bottom: 1px solid #e0e0e0;">${item.unit || '—'}</td>
        <td style="padding: 8px; border-bottom: 1px solid #e0e0e0; text-align: right;">$${parseFloat(item.unit_cost || 0).toFixed(2)}</td>
        <td style="padding: 8px; border-bottom: 1px solid #e0e0e0; text-align: center;">
          <button type="button" class="btn small select-item-btn">Select</button>
        </td>
      `;
      itemsTableBody.appendChild(row);
    });
    if (itemsNoResults) itemsNoResults.style.display = 'none';
  } else {
    if (itemsNoResults) itemsNoResults.style.display = 'block';
  }
}

// Helper function to filter items table
function filterItemsTable(itemBox) {
  const searchInput = itemBox.querySelector('.items-search-input');
  const query = searchInput.value.trim().toLowerCase();
  
  if (!itemBox.currentSupplierItems) return;
  
  if (query === '') {
    itemBox.filteredItems = [...itemBox.currentSupplierItems];
  } else {
    itemBox.filteredItems = itemBox.currentSupplierItems.filter(item => 
      item.name.toLowerCase().includes(query) ||
      (item.category && item.category.toLowerCase().includes(query)) ||
      (item.unit && item.unit.toLowerCase().includes(query))
    );
  }
  
  renderItemsTable(itemBox);
}

// Helper function to select an item and show details
function selectItem(itemBox, item) {
  const selectedItemDetails = itemBox.querySelector('.selected-item-details');
  const itemsTableContainer = itemBox.querySelector('.items-table-container');
  
  // Fill in the form fields
  itemBox.querySelector('.item-input').value = item.name;
  itemBox.querySelector('.item-id-hidden').value = item.item_id;
  itemBox.querySelector('.category-input').value = item.category || '';
  itemBox.querySelector('.category-hidden').value = item.category || '';
  itemBox.querySelector('.unit-input').value = item.unit || '';
  itemBox.querySelector('.unit-hidden').value = item.unit || '';
  itemBox.querySelector('.unit-cost-input').value = item.unit_cost || '';
  
  // Calculate initial total
  calculateItemTotal(itemBox.querySelector('.quantity-input'));
  
  // Show selected item details and hide table
  selectedItemDetails.style.display = 'block';
  itemsTableContainer.style.display = 'none';
}

// Helper function to show item table again (for change item)
function showItemTable(itemBox) {
  const selectedItemDetails = itemBox.querySelector('.selected-item-details');
  const itemsTableContainer = itemBox.querySelector('.items-table-container');
  
  selectedItemDetails.style.display = 'none';
  itemsTableContainer.style.display = 'block';
}

// Helper function to initialize supplier search for an item box
function initializeSupplierSearch(itemBox) {
  const dropdown = itemBox.querySelector('.supplier-dropdown');
  if (!dropdown) return;
  
  const input = dropdown.querySelector('.supplier-search');
  const hidden = dropdown.querySelector('.supplier-id-hidden');
  const panel = dropdown.querySelector('.supplier-search-results');
  const tbody = panel ? panel.querySelector('tbody') : null;
  const noResults = panel ? panel.querySelector('.supplier-no-results') : null;

  if (!input || !panel || !tbody) return;

  // show panel on focus
  input.addEventListener('focus', function() { 
    panel.style.display = 'block';
    filterRows('');
  });

  // filter as user types
  input.addEventListener('input', function() {
    var q = (this.value || '').trim().toLowerCase();
    filterRows(q);
  });

  function filterRows(query) {
    var rows = Array.from(tbody.querySelectorAll('tr.supplier-row'));
    var matches = 0;
    rows.forEach(function(r) {
      var name = (r.dataset.name || '').toLowerCase();
      var contact = (r.dataset.contact || '').toLowerCase();
      var email = (r.dataset.email || '').toLowerCase();
      if (!query || name.indexOf(query) !== -1 || contact.indexOf(query) !== -1 || email.indexOf(query) !== -1) {
        r.style.display = '';
        matches++;
      } else {
        r.style.display = 'none';
      }
    });
    if (noResults) noResults.style.display = (matches === 0 ? 'block' : 'none');
    panel.style.display = 'block';
  }

  // click row -> select supplier
  tbody.querySelectorAll('tr.supplier-row').forEach(function(row) {
    row.addEventListener('click', function() {
      var id = this.dataset.id;
      var name = this.dataset.name;
      if (id) {
        hidden.value = id;
        input.value = name;
        
        // Trigger change event to load items
        const event = new Event('change', { bubbles: true });
        hidden.dispatchEvent(event);
      } else {
        hidden.value = '';
        input.value = '';
      }
      panel.style.display = 'none';
    });
  });
}

function calculateItemTotal(input) {
  const itemBox = input.closest('.item-box');
  const quantity = parseFloat(itemBox.querySelector('.quantity-input').value) || 0;
  const unitCost = parseFloat(itemBox.querySelector('.unit-cost-input').value) || 0;
  const totalCost = quantity * unitCost;
  
  itemBox.querySelector('.total-cost').value = totalCost.toFixed(2);
}

function calculateGrandTotal() {
  let grandTotal = 0;
  document.querySelectorAll('.total-cost').forEach(input => {
    grandTotal += parseFloat(input.value) || 0;
  });
  
  document.getElementById('grandTotal').textContent = `$${grandTotal.toFixed(2)}`;
}

function showSummaryModal() {
  // Populate modal with form data - USING CORRECT FIELD NAMES
  document.getElementById('summary-requester').textContent = document.querySelector('input[name="requester_name"]').value;
  document.getElementById('summary-date-requested').textContent = document.getElementById('date-requested').value;
  document.getElementById('summary-priority').textContent = document.querySelector('select[name="priority_level"]').options[document.querySelector('select[name="priority_level"]').selectedIndex].text;
  
  const typeSelect = document.querySelector('select[name="type"]');
  const requisitionType = typeSelect ? typeSelect.options[typeSelect.selectedIndex].text : 'IN';
  document.getElementById('summary-type').textContent = requisitionType;

  // USE THE ACTUAL TITLE FIELD
  const titleInput = document.querySelector('input[name="title"]');
  document.getElementById('summary-title').textContent = titleInput ? titleInput.value : 'No title provided';
  
  document.getElementById('summary-date-needed').textContent = document.querySelector('input[name="needed_by"]').value;
  
  // Populate items
  const summaryItems = document.getElementById('summary-items');
  summaryItems.innerHTML = '';
  
  // Add header
  const headerRow = document.createElement('div');
  headerRow.className = 'summary-item-row header';
  headerRow.innerHTML = `
    <div>Item</div>
    <div>Quantity</div>
    <div>Unit Cost</div>
    <div>Total</div>
  `;
  summaryItems.appendChild(headerRow);
  
  // Add items
  let totalCost = 0;
  let hasValidItems = false;
  
  document.querySelectorAll('.item-box').forEach(itemBox => {
    const itemIdEl = itemBox.querySelector('.item-id-hidden');
    const itemNameEl = itemBox.querySelector('.item-input');
    const quantityEl = itemBox.querySelector('.quantity-input');
    const unitCostEl = itemBox.querySelector('.unit-cost-input');
    const totalCostEl = itemBox.querySelector('.total-cost');
    
    const itemId = itemIdEl ? itemIdEl.value.trim() : '';
    const itemName = itemNameEl ? itemNameEl.value : 'No item selected';
    const quantity = quantityEl ? quantityEl.value : '0';
    const unitCost = unitCostEl ? parseFloat(unitCostEl.value).toFixed(2) : '0.00';
    const itemTotal = totalCostEl ? parseFloat(totalCostEl.value).toFixed(2) : '0.00';
    
    // Only show items that have been selected
    if (itemId && quantity && parseFloat(quantity) > 0) {
      hasValidItems = true;
      totalCost += parseFloat(itemTotal);
      
      const itemRow = document.createElement('div');
      itemRow.className = 'summary-item-row';
      itemRow.innerHTML = `
        <div>${itemName}</div>
        <div>${quantity}</div>
        <div>$${unitCost}</div>
        <div>$${itemTotal}</div>
      `;
      summaryItems.appendChild(itemRow);
    }
  });
  
  // Show warning if no valid items
  if (!hasValidItems) {
    const warningRow = document.createElement('div');
    warningRow.className = 'summary-item-row';
    warningRow.style.color = '#dc3545';
    warningRow.style.fontWeight = 'bold';
    warningRow.innerHTML = `<div colspan="4" style="text-align: center;">No valid items selected. Please add at least one item.</div>`;
    summaryItems.appendChild(warningRow);
  }
  
  document.getElementById('summary-total-cost').textContent = `$${totalCost.toFixed(2)}`;
  
  // Show modal only if there are valid items
  if (hasValidItems) {
    document.getElementById('summaryModal').style.display = 'block';
  } else {
    alert('Please add at least one valid item to the requisition before submitting.');
  }
}

function validateRequisitionForm() {
  // Check title
  const titleInput = document.querySelector('input[name="title"]');
  if (!titleInput || !titleInput.value.trim()) {
    alert('Please enter a requisition title.');
    titleInput.focus();
    return false;
  }
  
  // Check description
  const descriptionInput = document.querySelector('textarea[name="description"]');
  if (!descriptionInput || !descriptionInput.value.trim()) {
    alert('Please enter a requisition description.');
    descriptionInput.focus();
    return false;
  }
  
  // Check date needed
  const neededByInput = document.querySelector('input[name="needed_by"]');
  if (!neededByInput || !neededByInput.value) {
    alert('Please select a date needed.');
    neededByInput.focus();
    return false;
  }
  
  // Check priority level
  const prioritySelect = document.querySelector('select[name="priority_level"]');
  if (!prioritySelect || !prioritySelect.value) {
    alert('Please select a priority level.');
    prioritySelect.focus();
    return false;
  }
  
  // Check if at least one item is selected with quantity > 0
  let hasValidItems = false;
  document.querySelectorAll('.item-box').forEach(box => {
    const itemIdEl = box.querySelector('.item-id-hidden');
    const qtyEl = box.querySelector('.quantity-input');
    const itemId = itemIdEl ? itemIdEl.value.trim() : '';
    const quantity = qtyEl ? parseFloat(qtyEl.value) : 0;
    
    if (itemId && quantity && quantity > 0) {
      hasValidItems = true;
    }
  });
  
  if (!hasValidItems) {
    alert('Please add at least one item to the requisition with quantity greater than 0.');
    return false;
  }
  
  return true;
}