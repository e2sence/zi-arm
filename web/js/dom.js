// Small helpers for building the panel.
export const $ = (id) => document.getElementById(id);

export function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}

export function btn(text, title, onClick) {
  const b = el('button', '', text);
  b.type = 'button';
  b.title = title;
  b.addEventListener('click', onClick);
  return b;
}

export function numberInput(value, label, onChange, step) {
  const i = el('input');
  i.type = 'number';
  i.step = step || 1;
  i.value = value;
  i.setAttribute('aria-label', label);
  i.addEventListener('change', () => { onChange(); i.blur(); });
  return i;
}

export function textInput(value, label, onChange, placeholder) {
  const i = el('input');
  i.type = 'text';
  i.value = value;
  i.placeholder = placeholder || '';
  i.setAttribute('aria-label', label);
  i.addEventListener('change', () => { onChange(i.value); i.blur(); });
  return i;
}

// A remembered choice of this browser. Storage may be unavailable; then nothing is remembered.
export function remember(key, value) {
  try {
    if (value === undefined) return localStorage.getItem(key);
    localStorage.setItem(key, value);
  } catch (e) { /* private mode, or storage disabled */ }
  return null;
}
