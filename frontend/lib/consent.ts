import { useSyncExternalStore } from 'react';
import { useApi } from './api';

// Google and Meta leave cookies in the browser, and that needs a yes. Nothing is loaded from them before it. This is only
// for the site, and the apps do not count anything. What counts the visits is chosen in the admin panel.

const KEY = 'consent';

export type Consent = 'yes' | 'no' | 'unknown' | 'asking';

export interface Measuring {
  /** False if the owner has turned off the question. Then nothing is counted. */
  ask: boolean;
  /** The id in Google Analytics, like G-ABC123. Empty if it is not used. */
  google: string;
  /** The id of the pixel in Meta, which is digits. Empty if it is not used. */
  meta: string;
}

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

/** What counts the visits. Nobody who has said no has to wait for the answer. */
export function useMeasuring(consent?: Consent): Measuring | undefined {
  return useApi<Measuring>('/measuring', undefined, { enabled: !!consent && consent !== 'no' }).data;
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

type Tell = (...args: unknown[]) => void;

/** How to tell Google something. It is not there until somebody has said yes. */
let google: Tell | undefined;

function load(address: string) {
  const script = document.createElement('script');
  script.async = true;
  script.src = address;
  document.head.append(script);
}

function startGoogle(id: string, browser: Record<string, unknown>) {
  browser[`ga-disable-${id}`] = false;
  if (google) return;
  const layer: unknown[] = (browser.dataLayer = []);
  // Google reads the list of arguments itself, and not an array
  google = function () {
    layer.push(arguments);
  } as Tell;
  google('js', new Date());
  // The yes is for counting the visits. Without this Google tells its network for ads about them too.
  google('consent', 'default', {
    analytics_storage: 'granted',
    ad_storage: 'denied',
    ad_user_data: 'denied',
    ad_personalization: 'denied',
  });
  google('config', id);
  load(`https://www.googletagmanager.com/gtag/js?id=${id}`);
}

function startMeta(id: string, browser: Record<string, unknown>) {
  const old = browser.fbq as Tell | undefined;
  if (old) return old('consent', 'grant');
  const waiting: unknown[] = [];
  // Meta's own script reads what is waiting, and then puts its function in "callMethod"
  const tell = function () {
    if (tell.callMethod) tell.callMethod.apply(tell, arguments);
    else waiting.push(arguments);
  } as Tell & { callMethod?: { apply: (self: unknown, args: IArguments) => void } };
  browser.fbq = browser._fbq = Object.assign(tell, { push: tell, loaded: true, version: '2.0', queue: waiting });
  tell('init', id);
  tell('track', 'PageView');
  load('https://connect.facebook.net/sv_SE/fbevents.js');
}

/** Starts to count, or stops and removes the cookies if somebody has changed their mind */
export function follow(consent?: Consent, measuring?: Measuring) {
  if (!isReal()) return;
  const browser = window as unknown as Record<string, unknown>;

  if (consent === 'yes' && measuring?.ask) {
    if (measuring.google) startGoogle(measuring.google, browser);
    if (measuring.meta) startMeta(measuring.meta, browser);
  } else if (consent === 'no') {
    if (measuring?.google) browser[`ga-disable-${measuring.google}`] = true;
    (browser.fbq as Tell | undefined)?.('consent', 'revoke');
    const domain = window.location.hostname.replace(/^www\./, '');
    for (const name of document.cookie.split('; ').map((cookie) => cookie.split('=')[0])) {
      if (/^(_ga|_fbp|_fbc)/.test(name)) document.cookie = `${name}=; max-age=0; path=/; domain=.${domain}`;
    }
  }
}

/** What we count besides the pages. The admin panel has a name for each of them, in google_numbers.py. */
type Happening = 'search' | 'filter_table' | 'select_content' | 'compare_teams' | 'follow_team' | 'share';

/** Tells Google what somebody does on the site. Only for those who have said yes, so in the apps nothing happens. */
export function tellGoogle(what: Happening, details: Record<string, string | undefined>) {
  if (state === 'yes') google?.('event', what, details);
}
