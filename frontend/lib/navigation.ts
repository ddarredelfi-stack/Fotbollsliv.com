import { router, useLocalSearchParams } from 'expo-router';
import { useSyncExternalStore } from 'react';
import { Platform } from 'react-native';
import type { IconName } from '../components/Icon';

interface MenuItem {
  href: string;
  title: string;
  /** For the menu at the bottom of a phone, where there is less room */
  short?: string;
  icon?: IconName;
}

/** What does not have an icon is only in the menu at the top */
export const MENU: MenuItem[] = [
  { href: '/tabell', title: 'Tabell', icon: 'table' },
  { href: '/skytteliga', title: 'Skytteliga', short: 'Skyttar', icon: 'ball' },
  { href: '/nyheter', title: 'Nyheter', icon: 'news' },
  { href: '/jamfor', title: 'Jämför lag' },
  { href: '/mitt-lag', title: 'Mitt lag', icon: 'heart' },
];

export const MORE: MenuItem[] = [
  { href: '/jamfor', title: 'Jämför lag' },
  { href: '/blogg', title: 'Blogg' },
  { href: '/om', title: 'Om Fotbollsliv' },
  { href: '/kontakt', title: 'Kontakt' },
  { href: '/kontakt', title: 'Annonsera' },
];

/** Go back, or to the table if the page was opened directly from a link and there is nothing to go back to */
export function goBack() {
  if (!router.canGoBack()) {
    router.replace('/tabell');
  } else if (Platform.OS === 'web') {
    window.history.back(); // The same as the browser's own button, so that the page is where the user left it
  } else {
    router.back();
  }
}

/** For something from after the "?" in the address. It is undefined until the page from the server has come to life, since
 * the page has to look exactly like it did when the site was built until then. */
export function useWhenReady<T>(value: T): T | undefined {
  return useSyncExternalStore(() => () => {}, () => value, () => undefined);
}

/** Something to choose that is in the address of the page, like ?division=Superettan, so that a link shows the same */
export function useChoice(name: string): [string | undefined, (value?: string) => void] {
  const value = useWhenReady(useLocalSearchParams()[name]);
  return [typeof value === 'string' ? value : undefined, (next) => router.setParams({ [name]: next })];
}
