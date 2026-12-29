import React from 'react';
import { Image, StyleSheet, Text, View } from 'react-native';
import { useApi } from '../lib/api';
import { BACKEND_URL } from '../lib/config';
import type { TeamShirt } from '../lib/teams';
import { colors, css, text } from '../lib/theme';
import { Press } from './Press';
import { Shirt } from './Shirt';
import { Heading } from './Texts';

export interface Post {
  id: string;
  title: string;
  excerpt: string;
  content: string;
  category: string;
  published_at: string | null;
  created_at: string;
  /** The ids of the teams in the text */
  teams: string[];
}

export interface BlogAnswer {
  posts: Post[];
  teams: Record<string, TeamShirt>;
}

const SHIRTS = 10; // In the picture

/** The day it was published: "3 januari 2027" */
export function postDay({ published_at, created_at }: Post): string {
  return new Date(published_at ?? created_at).toLocaleDateString('sv-SE', { day: 'numeric', month: 'long', year: 'numeric' });
}

/** A post in short, with the shirts of the teams it is about as the picture */
export function PostCard({ post, teams, level = 3, testID }: {
  post: Post; teams: BlogAnswer['teams']; level?: number; testID?: string;
}) {
  const shirts = post.teams.slice(0, SHIRTS).map((id) => teams[id].shirt);
  const perRow = shirts.length > 5 ? Math.ceil(shirts.length / 2) : Math.max(shirts.length, 3);
  return (
    <Press href={`/blogg/${encodeURIComponent(post.id)}`} testID={testID}>
      <View style={[styles.picture, css('post-picture free')]} aria-hidden>
        {(shirts.length ? shirts : ['own']).map((shirt) => (
          <Shirt key={shirt} of={shirt} size="small" style={[styles.shirt, { width: `${100 / perRow - 1}%` }]} />
        ))}
      </View>
      <Heading level={level} size={30} style={css('hover-heading')}>{post.title}</Heading>
      <Text style={[text(16, 400, colors.ink, 1.5), styles.text]}>{post.excerpt}</Text>
      <Text style={[text(14, 400, colors.muted), styles.day]}>{[post.category, postDay(post)].filter(Boolean).join(', ')}</Text>
    </Press>
  );
}

export interface Ad {
  id: string;
  image_url: string;
  link_url: string;
}

/** The ads from the admin panel. They always say that they are ads. */
export function Ads({ ads }: { ads: Ad[] }) {
  return ads.map((ad) => (
    <Press
      key={ad.id}
      href={ad.link_url || undefined}
      rel="sponsored"
      disabled={!ad.link_url}
      style={styles.ad}
      testID="ad-banner"
    >
      <Text style={text(14, 650, colors.muted)}>Annons</Text>
      <Image source={{ uri: BACKEND_URL + ad.image_url }} style={styles.image} resizeMode="contain" alt="Annons" />
    </Press>
  ));
}

export const useAds = () => useApi<{ ads: Ad[] }>('/ads').data?.ads ?? [];

const styles = StyleSheet.create({
  picture: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'center',
    rowGap: 10,
    marginBottom: 16,
    paddingVertical: 20,
    paddingHorizontal: 14,
    borderRadius: 18,
    backgroundColor: colors.surface,
  },
  shirt: { marginHorizontal: '0.5%', maxWidth: 220 },
  text: { marginTop: 10 },
  day: { marginTop: 8 },
  ad: {
    minHeight: 250,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    padding: 24,
    borderRadius: 18,
    borderWidth: 1,
    borderColor: colors.line,
    backgroundColor: '#f6f6f6',
  },
  image: { width: '100%', height: 180 },
});
