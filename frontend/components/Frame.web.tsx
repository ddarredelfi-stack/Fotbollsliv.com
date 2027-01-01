import { Slot, usePathname } from 'expo-router';
import React, { useEffect, useLayoutEffect, useRef } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { useAuth } from '../lib/auth';
import { askAgain, tellGoogle, useConsent, useMeasuring } from '../lib/consent';
import { CHANNELS, MENU } from '../lib/navigation';
import { colors, css, text } from '../lib/theme';
import { Consent } from './Consent';
import { Icon } from './Icon';
import { Later } from './Later';
import { Logo } from './Logo';
import { Notice } from './Notice';
import { Press, type PressProps } from './Press';
import { Heading } from './Texts';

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

/** Which teams people go to, whatever they press to get there. The first page of a visit is nothing that they have chosen
 * here, and Google does not listen that early. */
function useCountedTeams(path: string) {
  useEffect(() => {
    const [, kind, id] = path.split('/');
    if (kind === 'lag') tellGoogle('select_content', { content_type: kind, content_id: id });
  }, [path]);
}

/** Not needed when the owner has turned off the question */
const COOKIES: [string, PressProps] = ['Kakor', { onPress: askAgain, testID: 'cookies-btn' }];

/** What is around the pages on the site. The apps have Frame.tsx. */
export function Frame() {
  const path = usePathname();
  const { user, canLogIn } = useAuth();
  const measuring = useMeasuring(useConsent());
  useScrollPosition(path);
  useCountedTeams(path);
  const current = (href: string) => ({ 'aria-current': href === path ? 'page' : undefined });
  const account = user ? 'Ditt konto' : canLogIn && 'Logga in';
  const toAccount: [string, PressProps][] = account ? [[account, { href: '/login' }]] : [];

  return (
    <>
      <a className="skip" href="#main">Hoppa till innehållet</a>
      <Consent />

      {/* On a phone this is in front of the page, which can begin with a wall. See isTop in Wall.tsx. */}
      <View role="banner" style={[styles.header, css('header')]}>
        <Press href="/" aria-label="Fotbollsliv, till startsidan" style={[styles.logo, css('brand')]}>
          <Logo color="currentColor" />
        </Press>
        <View role="navigation" aria-label="Huvudmeny" style={[styles.menuBox, css('wide')]}>
          <Later width="wide" style={styles.menu}>
            {MENU.map(({ href, title }) => (
              <Press
                key={href}
                href={href}
                style={[styles.item, href === path && styles.current, css('menu-item')]}
                {...current(href)}
              >
                <Text style={text(16, 650, href === path ? colors.white : colors.ink)}>{title}</Text>
              </Press>
            ))}
          </Later>
        </View>
        {account && (
          <Press href="/login" style={[styles.account, css('account')]} {...current('/login')}>
            <Icon name="person" size={25} color="currentColor" />
            <Text style={[text(16, 650), css('account-text')]}>{account}</Text>
          </Press>
        )}
      </View>

      <Slot />

      <View role="contentinfo" style={[styles.footer, css('footer')]}>
        <Later style={css('footer-in')}>
          <View style={[styles.about, css('footer-about')]}>
            <Press href="/" aria-label="Fotbollsliv, till startsidan" style={[styles.logo, styles.left]}>
              <Logo color={colors.white} />
            </Press>
            <Text style={[text(16, 400, colors.onInk, 1.5), styles.explanation]}>
              Numret på ryggen är lagets plats i tabellen. Vi räknar varje lags poäng gånger seriens vikt, så att
              Allsvenskan och division 2 går att jämföra.
            </Text>
          </View>
          <Links
            title="Sajten"
            links={[
              ['Tabellen', { href: '/tabell' }], ['Skytteligan', { href: '/skytteliga' }], ['Nyheter', { href: '/nyheter' }],
              ['Jämför två lag', { href: '/jamfor' }], ['Bloggen', { href: '/blogg' }],
            ]}
          />
          <Links
            title="Fotbollsliv"
            links={[
              ['Så räknar vi', { href: '/om' }], ['Kontakt', { href: '/kontakt' }], ['Annonsera', { href: '/kontakt' }],
              ['Personuppgifter', { href: '/personuppgifter' }],
              ...(measuring?.ask === false ? [] : [COOKIES]), ...toAccount,
            ]}
          />
          <Links
            title="Upptäck"
            links={[
              ['Serierna', { href: '/serie/allsvenskan' }], ['Länen', { href: '/lan/stockholm' }], ['Derbyna', { href: '/derbyn' }],
            ]}
          />
          <Links title="Följ oss" links={CHANNELS.map(({ title, href }): [string, PressProps] => [title, { href }])} />
        </Later>
      </View>

      <Notice />

      <View role="navigation" aria-label="Huvudmeny" style={[styles.bottom, css('bottom narrow')]}>
        <Later width="narrow" style={styles.tabs}>
          {MENU.map(({ href, title, icon }) => icon && (
            <Press key={href} href={href} style={styles.tab} {...current(href)}>
              <Icon name={icon} size={23} color={href === path ? colors.ink : colors.muted} />
              <Text style={href === path ? text(13, 800, colors.ink, 1.2) : text(13, 650, colors.muted, 1.2)}>{title}</Text>
            </Press>
          ))}
        </Later>
      </View>
    </>
  );
}

function Links({ title, links }: { title: string; links: [string, PressProps][] }) {
  return (
    <View>
      <Heading level={2} size={21} color={colors.white} style={[styles.linksTitle, css('footer-title')]}>{title}</Heading>
      {links.map(([name, props]) => (
        <Press key={name} style={styles.link} {...props}>
          <Text style={[text(16, 400, colors.white), css('hover')]}>{name}</Text>
        </Press>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  logo: { minHeight: 44, justifyContent: 'center', alignSelf: 'center' },
  left: { alignSelf: 'flex-start' },
  menuBox: { marginLeft: 'auto' },
  menu: { flexDirection: 'row', gap: 2 },
  item: { minHeight: 44, justifyContent: 'center', paddingHorizontal: 15, borderRadius: 22 },
  current: { backgroundColor: colors.ink },
  account: {
    width: 48, height: 48, marginLeft: 12, borderRadius: 24, flexDirection: 'row', alignItems: 'center',
    justifyContent: 'center',
  },
  footer: { marginTop: 56, paddingTop: 34, paddingHorizontal: 20, backgroundColor: colors.ink },
  about: { alignItems: 'flex-start' },
  explanation: { marginTop: 8, maxWidth: 440 },
  linksTitle: { marginBottom: 4 },
  link: { alignSelf: 'flex-start', minWidth: 44, minHeight: 44, justifyContent: 'center' },
  bottom: { zIndex: 20, padding: 4, backgroundColor: colors.white, borderTopWidth: 1, borderTopColor: colors.line },
  tabs: { flexDirection: 'row' },
  tab: { flex: 1, minHeight: 54, alignItems: 'center', justifyContent: 'center', gap: 3 },
});
