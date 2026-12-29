// When the site is built, app/+html.tsx puts what a page needs from the API in its HTML. The page is then complete from
// the start, for visitors as well as for search engines, and asks the server for newer figures when it is on the screen.

/** An address in the API → the answer. All of data/pages.json when the site is built, and in a browser what is in the page. */
let answers: Record<string, unknown> = {};
let asked = new Set<string>();

if (typeof document !== 'undefined') {
  const script = document.getElementById('page-data');
  if (script?.textContent) answers = JSON.parse(script.textContent);
}

export function setAnswers(all: Record<string, unknown>) {
  answers = all;
}

/** `isNeeded` is false for what the page does not ask the server for until later */
export function savedAnswer<T>(address: string, isNeeded: boolean): T | undefined {
  if (isNeeded || address in answers) asked.add(address);
  return answers[address] as T | undefined;
}

/** What the page has asked for, to put in its HTML, and what there is no answer to until somebody opens the page, like the
 * news. Starts again from nothing for the next page. */
export function answersOfThisPage(): { answers: Record<string, unknown>; missing: string[] } {
  const addresses = [...asked];
  asked = new Set();
  return {
    answers: Object.fromEntries(addresses.filter((a) => a in answers).map((a) => [a, answers[a]])),
    // The page for "[slug]" does not know which team it is about
    missing: addresses.filter((a) => !(a in answers) && !a.includes('%5B')),
  };
}
