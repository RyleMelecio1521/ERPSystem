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
    'purchase_orders': 4
  };
  return filterMap[filter] || 1;
}

// Initialize when DOM is loaded
document.addEventListener("DOMContentLoaded", () => {
  // ... your existing code ...
  
  // Initialize approvals filtering
  initApprovalsFilter();
});
