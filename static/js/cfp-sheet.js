/* The CFP ladder (games/cfp/templates/cfp/_ladder.html), on the sheet and on
   the draft. Enhancement only: the form saves without it, and the server
   checks every number either way. A sheet filled in from a draft
   (data-unsaved) starts out unsaved.

   A "number" in here is a pick's rung, 1 to N: the value the form sends. The
   member only ever sees the points it pays, which are the options' text.

   Giving a pick a number puts it at that rung and slides the open picks in
   between by one, so nothing falls from the top to the bottom and the open
   numbers stay a full run. The rows then re-sort, highest number on top; a
   row that has kicked off keeps its number, and so its place. */
(function () {
  var form = document.querySelector('[data-cfp-sheet]');
  if (!form) return;
  var ladder = form.querySelector('.cfp-ladder');
  var note = form.querySelector('[data-note]');
  var multiplier = Number(form.dataset.multiplier);
  var still = window.matchMedia('(prefers-reduced-motion: reduce)');
  var dirty = 'unsaved' in form.dataset;

  function rows() { return Array.from(ladder.querySelectorAll('[data-row]')); }
  function select(row) { return row.querySelector('[data-num]'); }
  function number(row) {
    var s = select(row);
    return Number(s ? s.value : row.dataset.rung);
  }
  function openRows() { return rows().filter(select); }

  function remember() {
    openRows().forEach(function (row) { select(row).dataset.was = select(row).value; });
  }

  function describe() {
    var open = openRows();
    var made = open.filter(function (row) { return row.querySelector('input:checked'); }).length;
    note.textContent = made + ' of ' + open.length + ' ' + form.dataset.counted + (dirty ? '. Not saved yet' : '');
  }

  function paint() {
    var open = openRows();
    open.forEach(function (row, i) {
      row.querySelector('[data-dir="up"]').disabled = i === 0;
      row.querySelector('[data-dir="down"]').disabled = i === open.length - 1;
      row.querySelector('[data-unit]').textContent = number(row) * multiplier === 1 ? 'point' : 'points';
    });
    describe();
  }

  function sort() {
    var before = new Map(rows().map(function (row) { return [row, row.getBoundingClientRect().top]; }));
    var focused = document.activeElement;
    rows().sort(function (a, b) { return number(b) - number(a); })
      .forEach(function (row) { ladder.appendChild(row); });
    if (focused && ladder.contains(focused)) focused.focus({ preventScroll: true });
    if (still.matches) return;
    before.forEach(function (top, row) {
      var shift = top - row.getBoundingClientRect().top;
      if (shift) {
        row.animate([{ transform: 'translateY(' + shift + 'px)' }, { transform: 'none' }],
          { duration: 220, easing: 'cubic-bezier(.22, 1, .36, 1)' });
      }
    });
  }

  /* A sheet refused for a shared number comes back with it still shared, and
     place() needs every number once to slide the rows. Keep the order, and
     number it again from the top. */
  function untangle() {
    var open = openRows();
    if (new Set(open.map(number)).size === open.length) return;
    open.forEach(function (row, i) { select(row).value = select(row).options[i].value; });
    dirty = true;
  }

  function place(row, value) {
    var open = openRows();
    var numbers = open.map(function (r) { return select(r).dataset.was; });
    open.splice(open.indexOf(row), 1);
    open.splice(numbers.indexOf(value), 0, row);
    open.forEach(function (r, i) { select(r).value = numbers[i]; });
    remember();
    dirty = true;
    sort();
    paint();
  }

  ladder.addEventListener('change', function (e) {
    var row = e.target.closest('[data-row]');
    if (e.target.matches('[data-num]')) { place(row, e.target.value); return; }
    dirty = true;
    describe();
  });

  ladder.addEventListener('click', function (e) {
    var button = e.target.closest('[data-dir]');
    if (!button) return;
    var row = button.closest('[data-row]');
    var open = openRows();
    var other = open[open.indexOf(row) + (button.dataset.dir === 'up' ? -1 : 1)];
    if (!other) return;
    place(row, select(other).value);
    /* At either end the pressed button goes dark; keep the keyboard's place. */
    if (button.disabled) row.querySelector('[data-dir]:not(:disabled)').focus({ preventScroll: true });
  });

  form.addEventListener('submit', function () { dirty = false; });
  window.addEventListener('beforeunload', function (e) { if (dirty) e.preventDefault(); });

  form.querySelectorAll('[data-dir]').forEach(function (el) { el.hidden = false; });
  untangle();
  remember();
  paint();
})();
