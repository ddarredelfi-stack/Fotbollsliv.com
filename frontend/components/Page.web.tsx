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
  /** The address that the search engines should have, when the same page has more than one: "/derby/aik-djurgardens-if" */
  address?: string;
  /** What the page is about, in the words of schema.org */
  facts?: object;
  /** All the way out to the edges, for a page that begins with a wall. The rest of it is in an Inner, see Layout.tsx. */
  isFull?: boolean;
  /** Nothing on the page is on its way from the server, so the end of it can be on the screen from the start */
  isStill?: boolean;
  /** In the apps: is it one of the tabs at the bottom? */
  isTab?: boolean;
  children: React.ReactNode;
}

/** A page on the site. The menus around it are in Frame.web.tsx. */
export function Page({ title, description, image = '/api/share.jpg', isHidden, address, facts, isFull, isStill, children }: PageProps) {
  const path = usePathname();
  // The page for "[slug]" does not have an address of its own until somebody has opened it
  const url = !isHidden && !path.includes('[') && SITE_URL && SITE_URL + (address ?? path);
  useEndOfFirstPage();
  return (
    <>
      <Head>
        <title>{title.includes('Fotbollsliv') ? title : `${title} | Fotbollsliv`}</title>
        <meta name="description" content={description} />
        <meta property="og:title" content={title} />
        <meta property="og:description" content={description} />
        {!!SITE_URL && <meta property="og:image" content={SITE_URL + image} />}
        {url && <meta property="og:url" content={url} />}
        {url && <link rel="canonical" href={url} />}
        {isHidden && <meta name="robots" content="noindex" />}
        {facts && (
          <script type="application/ld+json">
            {JSON.stringify({ '@context': 'https://schema.org', ...facts }).replace(/</g, '\\u003c')}
          </script>
        )}
      </Head>
      <View role="main" id="main" style={[styles.page, css(`main${isFull ? '' : ' page padded'}${isStill ? ' still' : ''}`)]}>
        {children}
      </View>
    </>
  );
}

const styles = StyleSheet.create({
  page: { flexGrow: 1 },
});
