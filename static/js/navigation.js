(() => {
  const themeToggles = document.querySelectorAll('.theme-toggle');
  const setTheme = (dark) => {
    document.documentElement.classList.toggle('dark-theme', dark);
    localStorage.setItem('buildhub-theme', dark ? 'dark' : 'light');
    themeToggles.forEach((themeToggle) => {
      themeToggle.setAttribute('aria-label', dark ? 'Switch to light mode' : 'Switch to dark mode');
      themeToggle.setAttribute('title', dark ? 'Light mode' : 'Dark mode');
      themeToggle.setAttribute('aria-pressed', String(dark));
    });
  };

  if (themeToggles.length) {
    setTheme(document.documentElement.classList.contains('dark-theme'));
    themeToggles.forEach((themeToggle) => themeToggle.addEventListener('click', () => {
      setTheme(!document.documentElement.classList.contains('dark-theme'));
    }));
  }

  const button = document.querySelector('.navbar-toggle');
  const navigation = document.getElementById('site-navigation');
  if (!button || !navigation) return;

  const mobileViewport = window.matchMedia('(max-width: 1100px)');
  const mobileThemeToggle = document.querySelector('.theme-toggle-mobile');
  const setExpanded = (expanded) => {
    button.setAttribute('aria-expanded', String(expanded));
    button.hidden = !mobileViewport.matches;
    if (mobileThemeToggle) mobileThemeToggle.hidden = !mobileViewport.matches;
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
