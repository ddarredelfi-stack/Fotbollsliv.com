import { useSyncExternalStore } from 'react';

// Google Analytics leaves a cookie in the browser, and that needs a yes. Nothing is loaded from Google before it. This is
// only for the site, and the apps do not count anything.

const KEY = 'consent';
const ANALYTICS = 'G-YF6Y4F8S4R';

export type Consent = 'yes' | 'no' | 'unknown' | 'asking';

let state: Consent | undefined;
const listeners = new Set<() => void>();

function set(next: Consent) {
  state = next;
  listeners.forEach((listener) => listener());
}

function read(): Consent {
  if (!state) {
    try {
      const saved = localStorage.getItem(KEY);
      state = saved === 'yes' || saved === 'no' ? saved : 'unknown';
    } catch {
      state = 'no'; // Nothing can be saved in this browser, so the same question would come on every page
    }
  }
  return state;
}

/** Undefined until the page has come to life, since the question is not a part of the page */
export function useConsent(): Consent | undefined {
  return useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
    read,
    () => undefined
  );
}

/** Somebody wants to see the question again */
export function askAgain() {
  set('asking');
}

export function answer(isYes: boolean) {
  try {
    localStorage.setItem(KEY, isYes ? 'yes' : 'no');
  } catch {}
  set(isYes ? 'yes' : 'no');
}

/** Visits to test addresses must not end up in the statistics */
const isReal = () => window.location.hostname.endsWith('fotbollsliv.com');

/** Starts to count, or stops and removes the cookies if somebody has changed their mind */
export function follow(consent?: Consent) {
  if (!isReal() || (consent !== 'yes' && consent !== 'no')) return;
  const browser = window as unknown as Record<string, unknown>;
  browser[`ga-disable-${ANALYTICS}`] = consent === 'no';

  if (consent === 'no') {
    const domain = window.location.hostname.replace(/^www\./, '');
    for (const name of document.cookie.split('; ').map((cookie) => cookie.split('=')[0])) {
      if (name.startsWith('_ga')) document.cookie = `${name}=; max-age=0; path=/; domain=.${domain}`;
    }
  } else if (!browser.dataLayer) {
    const layer: unknown[] = (browser.dataLayer = []);
    // Google reads the list of arguments itself, and not an array
    const tell = function () {
      layer.push(arguments);
    } as (...args: unknown[]) => void;
    tell('js', new Date());
    tell('config', ANALYTICS);
    const script = document.createElement('script');
    script.async = true;
    script.src = `https://www.googletagmanager.com/gtag/js?id=${ANALYTICS}`;
    document.head.append(script);
  }
}
