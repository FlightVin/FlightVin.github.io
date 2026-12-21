(() => {
  const sidebarLayout = window.matchMedia('(min-width: 768px)');
  const laptopLayout = window.matchMedia('(min-width: 1024px) and (hover: hover) and (pointer: fine)');
  const archiveUrl = new URL('./', document.currentScript.src);
  const dateArchive = document.getElementById('blog-date-archive');

  function setArchiveLayout(archive) {
    archive.open = sidebarLayout.matches;
    sidebarLayout.addEventListener('change', event => {
      archive.open = event.matches;
    });
  }

  if (dateArchive) {
    setArchiveLayout(dateArchive);
    const earlierYears = ['2025', '2024'].map(year =>
      document.getElementById(`blogs-${year}`).parentElement
    );
    function setYearDefaults() {
      earlierYears.forEach(year => { year.open = !laptopLayout.matches; });
    }
    setYearDefaults();
    laptopLayout.addEventListener('change', setYearDefaults);
    return;
  }

  async function addArchiveToPost() {
    const response = await fetch(archiveUrl);
    if (!response.ok) return;
    const index = new DOMParser().parseFromString(await response.text(), 'text/html');
    const panel = index.querySelector('.blog-archive-panel');
    if (!panel) return;

    const currentPost = new URL('./', window.location.href).pathname;
    panel.querySelectorAll('a[href]').forEach(link => {
      link.href = new URL(link.getAttribute('href'), response.url);
      if (link.pathname === currentPost) link.setAttribute('aria-current', 'page');
    });

    const main = document.querySelector('.blog-container');
    const column = document.createElement('div');
    column.className = 'blog-reading-column';
    column.append(...main.childNodes);
    const layout = document.createElement('div');
    layout.className = 'blog-layout';
    layout.append(column, panel);
    main.classList.add('blog-with-archive');
    main.append(document.querySelector('.blog-topbar'), layout);
    setArchiveLayout(panel.querySelector('details'));
  }

  addArchiveToPost().catch(error => console.warn('Could not load the blog archive', error));
})();
