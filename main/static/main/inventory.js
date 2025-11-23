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
    const modal = document.getElementById('overrideModal');
    if (e.target === modal) {
        closeOverride();
    }
});


