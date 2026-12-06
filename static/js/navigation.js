(() => {
  const button = document.querySelector('.navbar-toggle');
  const navigation = document.getElementById('site-navigation');
  if (!button || !navigation) return;

  const mobileViewport = window.matchMedia('(max-width: 1100px)');
  const setExpanded = (expanded) => {
    button.setAttribute('aria-expanded', String(expanded));
    button.hidden = !mobileViewport.matches;
    navigation.hidden = mobileViewport.matches && !expanded;
  };

  button.addEventListener('click', () => {
    setExpanded(button.getAttribute('aria-expanded') !== 'true');
  });

  navigation.addEventListener('click', (event) => {
    if (mobileViewport.matches && event.target instanceof Element && event.target.closest('a, button')) {
      setExpanded(false);
    }
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && mobileViewport.matches && !navigation.hidden) {
      setExpanded(false);
      button.focus();
    }
  });

  setExpanded(false);
  mobileViewport.addEventListener('change', () => setExpanded(false));
})();
