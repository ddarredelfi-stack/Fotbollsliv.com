import { usePathname } from 'expo-router';
import Head from 'expo-router/head';
import React from 'react';
import { StyleSheet, View } from 'react-native';
import { SITE_URL } from '../lib/config';
import { css } from '../lib/theme';
import { useEndOfFirstPage } from './Later.web';

export interface PageProps {
  /** For the tab in the browser, for search engines and for those who get a link to the page */
  title: string;
  description: string;
  /** The picture that is shown with a link */
  image?: string;
  /** Keep the page out of the search engines */
  isHidden?: boolean;
  /** What the page is about, in the words of schema.org */
  facts?: object;
  /** In the apps: is there something to choose a season for, and is it one of the tabs at the bottom? */
  withSeasons?: boolean;
  isTab?: boolean;
  children: React.ReactNode;
}

/** A page on the site. The menus around it are in Frame.web.tsx. */
export function Page({ title, description, image = '/api/share.png', isHidden, facts, children }: PageProps) {
  const url = SITE_URL + usePathname();
  useEndOfFirstPage();
  return (
    <>
      <Head>
        <title>{title.includes('Fotbollsliv') ? title : `${title} | Fotbollsliv`}</title>
        <meta name="description" content={description} />
        <meta property="og:title" content={title} />
        <meta property="og:description" content={description} />
        {!!SITE_URL && <meta property="og:image" content={SITE_URL + image} />}
        {!!SITE_URL && !isHidden && <meta property="og:url" content={url} />}
        {!!SITE_URL && !isHidden && <link rel="canonical" href={url} />}
        {isHidden && <meta name="robots" content="noindex" />}
        {facts && (
          <script type="application/ld+json">
            {JSON.stringify({ '@context': 'https://schema.org', ...facts }).replace(/</g, '\\u003c')}
          </script>
        )}
      </Head>
      <View role="main" id="main" style={[styles.page, css('page main')]}>
        {children}
      </View>
    </>
  );
}

const styles = StyleSheet.create({
  page: { flexGrow: 1, gap: 40 },
});
