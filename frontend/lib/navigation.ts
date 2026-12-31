import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useSyncExternalStore } from 'react';
import { Platform } from 'react-native';
import type { IconName } from '../components/Icon';

interface MenuItem {
  href: string;
  title: string;
  icon?: IconName;
}

/** What does not have an icon is only in the menu at the top. A phone has room for five in the one at the bottom. */
export const MENU: MenuItem[] = [
  { href: '/', title: 'Tröjorna', icon: 'shirt' },
  { href: '/tabell', title: 'Tabellen', icon: 'table' },
  { href: '/skytteliga', title: 'Skytteligan', icon: 'ball' },
  { href: '/nyheter', title: 'Nyheter', icon: 'news' },
  { href: '/jamfor', title: 'Jämför' },
  { href: '/mitt-lag', title: 'Mitt lag', icon: 'star' },
];

export const EMAIL = 'kontakt@fotbollsliv.com';

export const CHANNELS = [
  { title: 'Instagram', name: '@fotbollsliv.com_', href: 'https://www.instagram.com/fotbollsliv.com_/' },
  { title: 'X', name: '@Fotbollslivcom', href: 'https://x.com/Fotbollslivcom' },
  { title: 'Facebook', name: 'Fotbollsliv', href: 'https://www.facebook.com/profile.php?id=61588288235618' },
];

/** At the end of every page on the site, and on Mitt lag in the apps */
export const MORE: MenuItem[] = [
  { href: '/om', title: 'Så räknar vi' },
  { href: '/kontakt', title: 'Kontakt' },
  { href: '/kontakt', title: 'Annonsera' },
  { href: '/personuppgifter', title: 'Personuppgifter' },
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

/** "2027-04-03". The site can have been built long ago, so it is undefined until the page has come to life. In Sweden the
 * day is at most two hours late, which is close enough. */
export function useToday(): string | undefined {
  return useWhenReady(new Date().toISOString().slice(0, 10));
}

/** For a part of a page that a link can go to, like /tabell#vantar. It comes after the rest of the page, so the browser can
 * not find it on its own. The end of the address is then taken away, so that the page is where the user left it when they
 * come back to it. */
export function useLinkedPart(id: string) {
  const { '#': linked } = useLocalSearchParams();
  useEffect(() => {
    if (linked !== id) return;
    if (Platform.OS === 'web') {
      const part = document.getElementById(id)!;
      part.scrollIntoView();
      part.focus({ preventScroll: true }); // For those who listen to the page, or do not have a mouse
    }
    router.setParams({ '#': '' });
  }, [linked, id]);
}

/** Something to choose that is in the address of the page, like ?division=Superettan, so that a link shows the same */
export function useChoice(name: string): [string | undefined, (value?: string) => void] {
  const value = useWhenReady(useLocalSearchParams()[name]);
  return [typeof value === 'string' ? value : undefined, (next) => router.setParams({ [name]: next })];
}
