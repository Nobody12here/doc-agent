// Runs before first paint so a saved or system dark theme does not flash light.
(function () {
  var saved = null;
  try { saved = localStorage.getItem('theme'); } catch { /* storage blocked */ }
  var dark = saved ? saved === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
})();
