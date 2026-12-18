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
