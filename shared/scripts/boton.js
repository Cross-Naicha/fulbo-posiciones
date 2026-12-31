(function() {
  const container = document.getElementById('fabMenu');
  const mainBtn = document.getElementById('btnFabMain');
  const upBtn = document.getElementById('btnScrollUp');

  if (!mainBtn || !container) return;

  function setOpen(open) {
    container.classList.toggle('open', open);
    mainBtn.setAttribute('aria-expanded', String(open));
  }

  mainBtn.onclick = (e) => {
    e.stopPropagation();
    setOpen(!container.classList.contains('open'));
  };

  if (upBtn) {
    upBtn.onclick = () => window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  document.addEventListener('click', (e) => {
    if (!container.contains(e.target)) setOpen(false);
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && container.classList.contains('open')) {
      setOpen(false);
      mainBtn.focus();
    }
  });
})();
