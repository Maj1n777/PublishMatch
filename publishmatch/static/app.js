const toggle = document.querySelector('#toggle');
const sidebar = document.querySelector('#sidebar');

function setMenu(open) {
  sidebar.classList.toggle('open', open);
  toggle.setAttribute('aria-expanded', String(open));
}

toggle.addEventListener('click', () => setMenu(!sidebar.classList.contains('open')));
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && sidebar.classList.contains('open')) {
    setMenu(false);
    toggle.focus();
  }
});
document.addEventListener('click', event => {
  if (!sidebar.contains(event.target) && !toggle.contains(event.target)) setMenu(false);
});

document.querySelectorAll('.dismiss').forEach(button => {
  button.addEventListener('click', () => button.closest('.alert').remove());
});

document.querySelectorAll('.experience').forEach(row => {
  const box = row.querySelector('[type=checkbox]');
  const count = row.querySelector('[type=number]');
  function update() {
    count.disabled = !box.checked;
    count.required = box.checked;
  }
  box.addEventListener('change', update);
  update();
});

const gameSelect = document.querySelector('#game');
if (gameSelect) {
  gameSelect.addEventListener('change', () => gameSelect.form.requestSubmit());
  gameSelect.form.querySelector('button').hidden = true;
}

const weights = document.querySelector('#weights');
if (weights) {
  const inputs = [...weights.querySelectorAll('input[type=number]')];
  const sum = weights.querySelector('output');
  const hint = weights.querySelector('#weight-hint');
  const stale = document.querySelector('.stale');

  function updateWeights() {
    const total = inputs.reduce((value, field) => value + field.valueAsNumber, 0);
    const valid = inputs.every(field => field.validity.valid);
    const ready = valid && total === 100;
    sum.value = Number.isFinite(total) ? total + '%' : '—';
    sum.classList.toggle('invalid', !ready);
    hint.classList.toggle('invalid', !ready);
    hint.textContent = !valid ? 'Укажите целые веса от 0 до 100.'
      : total !== 100 ? 'Сумма весов должна быть равна 100%.' : '';
    weights.querySelector('button').disabled = !ready;
    if (stale) stale.hidden = inputs.every(field => field.value === field.defaultValue);
  }
  weights.addEventListener('input', updateWeights);
  updateWeights();
}

const filter = document.querySelector('#project-filter');
if (filter) {
  filter.form.querySelector('button').hidden = true;
  filter.addEventListener('change', () => filter.form.requestSubmit());
}

const selection = document.querySelector('#offer-selection');
if (selection) {
  const boxes = [...selection.querySelectorAll('input[type=checkbox]')];
  const clear = selection.querySelector('.clear-offers');
  const submit = selection.querySelector('[type=submit]');
  const total = selection.querySelector('#selection-total');
  const guide = selection.querySelector('#selection-guide');

  function updateSelection() {
    const checked = boxes.filter(box => box.checked);
    const count = checked.length;
    const project = checked[0]?.dataset.project;
    const mixed = checked.some(box => box.dataset.project !== project);
    boxes.forEach(box => {
      box.disabled = !box.checked && (count >= 4 || (count > 0 && box.dataset.project !== project));
    });
    submit.disabled = mixed || count < 2 || count > 4;
    clear.hidden = count === 0;
    total.textContent = 'Выбрано для сравнения — ' + count + ' из 4';
    guide.textContent = mixed ? 'Оставьте предложения только одного проекта.'
      : count > 4 ? 'Оставьте до четырёх предложений.'
      : count === 1 ? 'Выберите ещё одно предложение этого проекта.'
      : 'Можно сравнить от 2 до 4 предложений одного проекта.';
  }

  clear.addEventListener('click', () => {
    boxes.forEach(box => { box.checked = false; });
    updateSelection();
  });
  selection.addEventListener('change', updateSelection);
  window.addEventListener('pageshow', updateSelection);
  updateSelection();
}

const comparison = document.querySelector('#comparison');
if (comparison) {
  const controls = document.querySelector('.table-scroll');
  const [left, right] = controls.querySelectorAll('button');
  const column = comparison.querySelector('thead th:nth-child(2)');
  function updateScrollControls() {
    const max = comparison.scrollWidth - comparison.clientWidth;
    controls.hidden = max <= 1;
    left.disabled = comparison.scrollLeft <= 1;
    right.disabled = comparison.scrollLeft >= max - 1;
  }
  left.addEventListener('click', () => comparison.scrollBy(-column.offsetWidth, 0));
  right.addEventListener('click', () => comparison.scrollBy(column.offsetWidth, 0));
  comparison.addEventListener('scroll', updateScrollControls);
  new ResizeObserver(updateScrollControls).observe(comparison);
  updateScrollControls();
}
