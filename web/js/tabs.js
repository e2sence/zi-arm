// The tabs: Work (the operator runs a program), Move (by hand), Program (teaching), Controllers.
// Which blocks a tab shows is in css/layout.css, by the page's data-tab. The event log under them
// folds to its title.
import { $, remember } from './dom.js';

export const TABS = ['run', 'move', 'program', 'ctl'];

export function createTabs(app, onChange) {
  const page = $('tabs').closest('.app'), buttons = [...$('tabs').children];

  function show(tab) {
    app.S.tab = TABS.includes(tab) ? tab : 'run';
    page.dataset.tab = app.S.tab;
    buttons.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.tab === app.S.tab)));
    remember('zi_tab', app.S.tab);
    onChange();
  }
  buttons.forEach((b) => b.addEventListener('click', () => show(b.dataset.tab)));

  const fold = $('log-fold');
  function folded(yes) {
    $('logbar').classList.toggle('folded', yes);
    fold.setAttribute('aria-expanded', String(!yes));
    remember('zi_log', yes ? 'folded' : 'open');
  }
  fold.addEventListener('click', () => folded(fold.getAttribute('aria-expanded') === 'true'));
  folded(remember('zi_log') === 'folded');

  return { start: () => show(remember('zi_tab')) };
}
