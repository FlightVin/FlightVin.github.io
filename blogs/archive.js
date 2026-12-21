(() => {
  const sidebarLayout = window.matchMedia('(min-width: 768px)');
  const dateArchive = document.getElementById('blog-date-archive');

  if (!dateArchive) return;
  dateArchive.open = sidebarLayout.matches;
  sidebarLayout.addEventListener('change', event => {
    dateArchive.open = event.matches;
  });

  const earlierYears = document.querySelectorAll('#blogs-2025, #blogs-2024');
  if (!earlierYears.length) return;
  const laptopLayout = window.matchMedia('(min-width: 1024px) and (hover: hover) and (pointer: fine)');
  function setYearDefaults() {
    earlierYears.forEach(heading => { heading.parentElement.open = !laptopLayout.matches; });
  }
  setYearDefaults();
  laptopLayout.addEventListener('change', setYearDefaults);
})();
