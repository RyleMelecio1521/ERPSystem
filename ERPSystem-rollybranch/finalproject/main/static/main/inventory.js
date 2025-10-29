const links = document.querySelectorAll('.menu-link');
        const sections = document.querySelectorAll('.content-section');

        links.forEach(link => {
            link.addEventListener('click', e => {
                e.preventDefault();

                // Remove active class from all links and sections
                links.forEach(l => l.classList.remove('active'));
                sections.forEach(s => s.classList.remove('active'));

                // Add active class to clicked link and target section
                link.classList.add('active');
                const target = document.getElementById(link.dataset.section);
                target.classList.add('active');
            });
});