/* Refresh per-paper citation counts from assets/scholar.json.
   The JSON is rewritten twice a week by .github/workflows/scholar.yml via
   SerpAPI; the numbers hard-coded in index.html stay as the no-JS fallback. */
(function () {
  var spans = document.querySelectorAll('.cites[data-cluster]');
  if (!spans.length || !window.fetch) return;

  function render(el, n) {
    if (typeof n !== 'number') return;
    if (n > 0) {
      el.innerHTML = '&middot; ' + n.toLocaleString('en-US') + ' citations';
      el.removeAttribute('hidden');
    } else {
      el.textContent = '';
      el.setAttribute('hidden', '');
    }
  }

  fetch('assets/scholar.json', { cache: 'no-store' })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (data) {
      if (!data || !data.papers) return;
      Array.prototype.forEach.call(spans, function (el) {
        render(el, data.papers[el.getAttribute('data-cluster')]);
      });
    })
    .catch(function () { /* keep the static numbers */ });
})();
