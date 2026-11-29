// Small "loading" dots while a new airport is connected from open data (takes about 5–25 s).
// Styles: css/onboarding.css.
import { el } from './api.js';

/** Append "● ● ● text" to `container`; returns a function that removes it. */
export function showLoadingDots(container, text) {
  const node = el('span', { class: 'dots-loader', role: 'status' },
    el('span', { class: 'dots', 'aria-hidden': 'true' }, el('i'), el('i'), el('i')),
    el('span', {}, text));
  container.append(node);
  return () => node.remove();
}
