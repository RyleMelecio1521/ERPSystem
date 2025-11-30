document.addEventListener("DOMContentLoaded", () => {
  initSidebarNavigation();
  initRoleBars();
  initApprovalsFilter();
});

// Sidebar nav
function initSidebarNavigation() {
  const links = document.querySelectorAll(".sidebar a");
  const pages = document.querySelectorAll(".page");

  links.forEach(link => {
    link.addEventListener("click", e => {
      e.preventDefault();
      links.forEach(l => l.classList.remove("active"));
      pages.forEach(p => p.classList.remove("active"));

      link.classList.add("active");
      const target = link.getAttribute("data-page");
      document.getElementById(target).classList.add("active");
    });
  });

  const addEmployeeBtn = document.querySelector(".btn-primary");
  if (addEmployeeBtn) {
    addEmployeeBtn.addEventListener("click", e => {
      e.preventDefault();
      document.querySelector('[data-page="manage-users"]').click();
    });
  }
}

// Role bars
function initRoleBars() {
  const roleBars = document.querySelectorAll('.role-bar[data-percent]');
  roleBars.forEach(bar => {
    const p = parseInt(bar.getAttribute('data-percent') || '0', 10);
    bar.style.width = Math.min(Math.max(p, 0), 100) + '%';
  });
}

// Approvals filtering
function initApprovalsFilter() {
  const filterTabs = document.querySelectorAll('.filter-tab');
  const approvalSections = document.querySelectorAll('.approval-section');
  const allSection = document.querySelector('[data-section="all"]');

  // store original HTML to restore later
  const allOriginalHTML = allSection ? allSection.innerHTML : '';

  filterTabs.forEach(tab => {
    tab.addEventListener('click', () => {
      filterTabs.forEach(t => t.classList.remove('active'));
      tab.classList.add('active');

      const filter = tab.getAttribute('data-filter');
      approvalSections.forEach(section => section.classList.remove('active'));

      if (filter === 'all') {
        if (allSection) {
          allSection.innerHTML = allOriginalHTML; // restore original content
          allSection.classList.add('active');
        }
        return;
      }

      const targetSection = document.querySelector(`[data-section="${filter}"]`);
      if (!allSection || !targetSection) return;

      let filteredHTML = '';

      allOriginalHTML && (() => {
        // create a temporary div to parse original HTML
        const tempDiv = document.createElement('div');
        tempDiv.innerHTML = allOriginalHTML;

        tempDiv.querySelectorAll('.approval-category').forEach(category => {
          const heading = category.querySelector('h3').innerText.toLowerCase();

          if (filter === 'items' && heading.includes('new items')) {
            filteredHTML += category.outerHTML;
          } else if (filter === 'requisitions' && (heading.includes('stock in') || heading.includes('stock out'))) {
            filteredHTML += category.outerHTML;
          } else if (filter === 'overrides' && heading.includes('stock override')) {
            filteredHTML += category.outerHTML;
          } else if (filter === 'purchase_orders' && heading.includes('purchase orders')) {
            filteredHTML += category.outerHTML;
          }
        });
      })();

      targetSection.innerHTML = filteredHTML;
      targetSection.classList.add('active');
    });
  });
}