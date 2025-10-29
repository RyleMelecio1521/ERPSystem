const links = document.querySelectorAll('.menu-link');
        const sections = document.querySelectorAll('.content-section');

        links.forEach(link => {
            link.addEventListener('click', e => {
                e.preventDefault();

                links.forEach(l => l.classList.remove('active'));
                sections.forEach(s => s.classList.remove('active'));

                
                link.classList.add('active');
                const target = document.getElementById(link.dataset.section);
                target.classList.add('active');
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