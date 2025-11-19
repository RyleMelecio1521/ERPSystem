// Set current date
document.addEventListener('DOMContentLoaded', function() {
  const now = new Date();
  const formattedDate = now.toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'long',
    day: 'numeric'
  });
  document.getElementById('date-requested').value = formattedDate;
  
  // Calculate total costs when quantity or unit cost changes
  document.addEventListener('input', function(e) {
    if (e.target.classList.contains('quantity-input') || e.target.classList.contains('unit-cost-input')) {
      calculateItemTotal(e.target);
      calculateGrandTotal();
    }
  });
  
  // Auto-populate category and unit when item is selected
  document.addEventListener('change', function(e) {
    if (e.target.classList.contains('item-select')) {
      const selectedOption = e.target.options[e.target.selectedIndex];
      if (selectedOption.value) {
        const unit = selectedOption.getAttribute('data-unit');
        const category = selectedOption.getAttribute('data-category');
        
        const itemBox = e.target.closest('.item-box');
        const unitSelect = itemBox.querySelector('.unit-select');
        const categorySelect = itemBox.querySelector('.category-select');
        
        if (unit && unitSelect) {
          unitSelect.value = unit;
        }
        
        if (category && categorySelect) {
          categorySelect.value = category;
        }
      }
    }
  });
  
  // Add new item
  document.getElementById('addItem').addEventListener('click', function() {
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
    
    newItemBox.querySelectorAll('select').forEach(select => {
      select.selectedIndex = 0;
    });
    
    newItemBox.querySelectorAll('textarea').forEach(textarea => {
      textarea.value = '';
    });
    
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
  document.getElementById('requisitionForm').addEventListener('submit', function(e) {
    e.preventDefault();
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
  
  confirmBtn.addEventListener('click', function() {
    // Actually submit the form
    document.getElementById('requisitionForm').submit();
  });
  
  window.addEventListener('click', function(e) {
    if (e.target === modal) {
      modal.style.display = 'none';
    }
  });
});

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
  // Populate modal with form data
  document.getElementById('summary-requester').textContent = document.querySelector('input[name="requester_name"]').value;
  document.getElementById('summary-date-requested').textContent = document.getElementById('date-requested').value;
  document.getElementById('summary-priority').textContent = document.querySelector('select[name="priority_level"]').options[document.querySelector('select[name="priority_level"]').selectedIndex].text;
  document.getElementById('summary-title').textContent = document.querySelector('input[name="remarks"]').value;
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
  document.querySelectorAll('.item-box').forEach(itemBox => {
    const itemName = itemBox.querySelector('.item-select').options[itemBox.querySelector('.item-select').selectedIndex].text;
    const quantity = itemBox.querySelector('.quantity-input').value;
    const unitCost = parseFloat(itemBox.querySelector('.unit-cost-input').value).toFixed(2);
    const itemTotal = parseFloat(itemBox.querySelector('.total-cost').value).toFixed(2);
    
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
  });
  
  document.getElementById('summary-total-cost').textContent = `$${totalCost.toFixed(2)}`;
  
  // Show modal
  document.getElementById('summaryModal').style.display = 'block';
}

document.addEventListener('change', function(e) {
  if (e.target.classList.contains('item-select')) {
    const selectedOption = e.target.options[e.target.selectedIndex];
    if (selectedOption.value) {
      const unit = selectedOption.getAttribute('data-unit');
      const category = selectedOption.getAttribute('data-category');
      const unitCost = selectedOption.getAttribute('data-cost');
      
      const itemBox = e.target.closest('.item-box');
      const unitSelect = itemBox.querySelector('.unit-select');
      const categorySelect = itemBox.querySelector('.category-select');
      const unitCostInput = itemBox.querySelector('.unit-cost-input');
      
      if (unit && unitSelect) {
        unitSelect.value = unit;
      }
      
      if (category && categorySelect) {
        categorySelect.value = category;
      }
      
      if (unitCost && unitCostInput) {
        unitCostInput.value = unitCost;
        // Trigger calculation
        calculateItemTotal(unitCostInput);
      }
    }
  }
});