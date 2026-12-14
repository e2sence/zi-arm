// The operator's language. The process speaks in codes (docs/PROTOCOL.md); every word the page
// shows comes from the dictionaries in lang/, one set per language:
//   <lang>.js       the protocol's codes and the controllers' codes in words
//   <lang>.ui.js    what the page's modules put on the screen themselves
//   <lang>.page.js  the page's standing words by the keys of index.html (data-t); Russian is
//                   what index.html itself says, so it has no such file
// `texts` holds the chosen language; modules read it at the moment they draw.
import * as enCodes from './lang/en.js';
import enPage from './lang/en.page.js';
import * as enUi from './lang/en.ui.js';
import * as ruCodes from './lang/ru.js';
import * as ruUi from './lang/ru.ui.js';
import * as zhCodes from './lang/zh.js';
import zhPage from './lang/zh.page.js';
import * as zhUi from './lang/zh.ui.js';

export const LANGUAGES = { ru: 'Русский', en: 'English', zh: '中文' };
const WORDS = { ru: { ...ruCodes, ...ruUi, page: null }, en: { ...enCodes, ...enUi, page: enPage }, zh: { ...zhCodes, ...zhUi, page: zhPage } };

export const texts = {};

export function setLanguage(code) {
  Object.keys(texts).forEach((key) => delete texts[key]);
  Object.assign(texts, WORDS[code], { language: code });
}

// The language to start in: the one chosen before, else the browser's if it is one of ours, else Russian.
export function chosen(saved, browser) {
  const known = (code) => (code && LANGUAGES[code.slice(0, 2).toLowerCase()] ? code.slice(0, 2).toLowerCase() : null);
  return known(saved) || known(browser) || 'ru';
}

// Put the standing words of the chosen language into the page: data-t names an element's text,
// data-t-title, data-t-placeholder and data-t-aria-label its attributes. Russian is left as written.
export function wordPage(root) {
  root.documentElement.lang = texts.language;
  if (!texts.page) return;
  root.querySelectorAll('[data-t]').forEach((e) => { e.textContent = texts.page[e.dataset.t]; });
  ['title', 'placeholder', 'aria-label'].forEach((name) => {
    root.querySelectorAll(`[data-t-${name}]`).forEach((e) => e.setAttribute(name, texts.page[e.getAttribute('data-t-' + name)]));
  });
}

setLanguage('ru');
