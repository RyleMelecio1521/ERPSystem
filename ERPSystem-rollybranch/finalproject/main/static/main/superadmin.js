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
