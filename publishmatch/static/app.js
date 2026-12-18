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
