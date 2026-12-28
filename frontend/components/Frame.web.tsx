import { Slot, usePathname } from 'expo-router';
import React, { useEffect, useLayoutEffect, useRef } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../lib/auth';
import { MENU, MORE } from '../lib/navigation';
import { colors, css, text } from '../lib/theme';
import { Icon } from './Icon';
import { Later } from './Later';
import { Wide } from './Layout';
import { Press } from './Press';
import { SeasonPicker } from './SeasonPicker';

const useBrowserEffect = typeof window === 'undefined' ? useEffect : useLayoutEffect;

/** How far down the user was on each page */
const positions: Record<string, number> = {};

/** A new page starts at the top. When the user goes back, the page is where they left it. */
function useScrollPosition(path: string) {
  const shown = useRef(path);

  useEffect(() => {
    const scrolled = () => {
      if (window.location.pathname === shown.current) positions[shown.current] = window.scrollY;
    };
    // The browser only gets it right when a page is loaded again
    const takeOver = () => {
      window.history.scrollRestoration = 'manual';
    };
    const letGo = () => {
      window.history.scrollRestoration = 'auto';
    };
    takeOver();
    window.addEventListener('scroll', scrolled, { passive: true });
    window.addEventListener('pageshow', takeOver);
    window.addEventListener('pagehide', letGo);
    return () => {
      letGo();
      window.removeEventListener('scroll', scrolled);
      window.removeEventListener('pageshow', takeOver);
      window.removeEventListener('pagehide', letGo);
    };
  }, []);

  useBrowserEffect(() => {
    if (shown.current === path) return;
    shown.current = path;
    // The address has changed already if the user went back. For a new page it changes after this.
    const isBack = window.location.pathname === path;
    window.scrollTo(0, isBack ? (positions[path] ?? 0) : 0);
  }, [path]);
}

/** What is around the pages on the site. The apps have Frame.tsx. */
export function Frame() {
  const path = usePathname();
  const { user } = useAuth();
  useScrollPosition(path);

  const isTeam = path.startsWith('/lag/');
  const hasSeasons = ['/', '/tabell', '/skytteliga', '/jamfor'].includes(path); // A team has its years on its page
  // The start page and the pages of the teams are parts of the table
  const isIn = (href: string) => href === path || (href === '/tabell' && (path === '/' || isTeam));
  const current = (href: string) => ({ 'aria-current': href === path ? 'page' : undefined });

  return (
    <>
      <a className="skip" href="#main">Hoppa till innehållet</a>

      {/* On a phone the scarf of a team is at the top of its page, instead of this. See .over in app/+html.tsx. */}
      <View role="banner" style={[styles.header, css('page header')]}>
        <Press href="/" aria-label="Fotbollsliv, till startsidan" style={styles.logo}>
          <Text style={[text(22, 700), styles.logoText]}>fotbollsliv</Text>
        </Press>
        <View role="navigation" aria-label="Huvudmeny" style={[styles.menuBox, css('wide')]}>
          <Later width="wide" style={styles.menu}>
            {MENU.filter(({ href }) => href !== '/mitt-lag').map(({ href, title }) => (
              <Press key={href} href={href} style={styles.item} {...current(href)}>
                <Text style={text(16, isIn(href) ? 700 : 500)}>{title}</Text>
              </Press>
            ))}
          </Later>
        </View>
        {hasSeasons && <SeasonPicker />}
        <Wide>
          <Press href="/mitt-lag" style={styles.button} {...current('/mitt-lag')}>
            <Text style={text(16, 600, colors.white)}>Mitt lag</Text>
          </Press>
        </Wide>
      </View>

      <Slot />

      <View role="contentinfo" style={[styles.footer, css('page footer')]}>
        <View role="navigation" aria-label="Mer om Fotbollsliv">
          <Later style={styles.links}>
            {[...MORE, { href: '/login', title: user ? 'Min profil' : 'Logga in' }].map(({ href, title }) => (
              <Press key={title} href={href} style={styles.item} {...current(href)}>
                <Text style={text(15, 500)}>{title}</Text>
              </Press>
            ))}
          </Later>
        </View>
        <Text style={text(14, 400, colors.muted)}>© Fotbollsliv.com. Alla rättigheter förbehållna.</Text>
      </View>

      <View role="navigation" aria-label="Huvudmeny" style={[styles.bottom, css('bottom narrow')]}>
        <Later width="narrow" style={styles.tabs}>
          {MENU.map(({ href, title, short, icon }) => icon && (
            <Press key={href} href={href} style={styles.tab} {...current(href)}>
              <Icon name={icon} size={22} color={isIn(href) ? colors.ink : colors.muted} />
              <Text style={text(13, isIn(href) ? 700 : 500, isIn(href) ? colors.ink : colors.muted, 1.2)}>
                {short ?? title}
              </Text>
            </Press>
          ))}
        </Later>
      </View>
    </>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: 'row', alignItems: 'center', gap: 24 },
  logo: { minHeight: 44, justifyContent: 'center' },
  logoText: { letterSpacing: -0.9 },
  menuBox: { flexGrow: 1 },
  menu: { flexDirection: 'row', alignItems: 'center', gap: 24 },
  item: { minWidth: 44, minHeight: 44, justifyContent: 'center' },
  button: {
    minHeight: 44,
    justifyContent: 'center',
    paddingHorizontal: 22,
    borderRadius: 22,
    backgroundColor: colors.ink,
  },
  footer: { marginTop: 56, paddingTop: 20, gap: 8 },
  links: { flexDirection: 'row', flexWrap: 'wrap', columnGap: 22 },
  bottom: { zIndex: 10, backgroundColor: colors.white, borderTopWidth: 1, borderTopColor: colors.line },
  tabs: { flexDirection: 'row' },
  tab: { flex: 1, height: 62, alignItems: 'center', justifyContent: 'center', gap: 3 },
});
