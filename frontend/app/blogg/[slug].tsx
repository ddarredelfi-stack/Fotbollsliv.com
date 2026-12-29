import { useLocalSearchParams } from 'expo-router';
import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { postDay, type BlogAnswer } from '../../components/Blog';
import { ErrorState, Loading, Missing } from '../../components/ErrorState';
import { Inner, Part } from '../../components/Layout';
import { notify } from '../../components/Notice';
import { Page } from '../../components/Page';
import { Button } from '../../components/Press';
import { Shirt } from '../../components/Shirt';
import { TeamList } from '../../components/Teams';
import { Paragraph, SectionTitle, Title } from '../../components/Texts';
import { GREY_WALL, Wall } from '../../components/Wall';
import { useApi } from '../../lib/api';
import { useWhenReady } from '../../lib/navigation';
import { share } from '../../lib/share';
import type { Team } from '../../lib/teams';
import { colors, css, text, vw } from '../../lib/theme';

/** The posts are written in the admin panel, so none of them exists when the site is built. They all use the page for
 * "[slug]". What Facebook and others show with a link to one is in backend/sharing.py. */
export async function generateStaticParams(): Promise<{ slug: string }[]> {
  return [];
}

const LONG_TITLE = 60; // More letters than this need a smaller size

export default function PostScreen() {
  const slug = useWhenReady(useLocalSearchParams<{ slug: string }>().slug);
  const { data, error } = useApi<BlogAnswer>('/blog');
  const post = data?.posts.find(({ id }) => id === slug);
  const ids = post?.teams ?? [];
  const { data: found } = useApi<{ teams: Team[] }>('/teams', { ids: ids.join(',') }, { enabled: !!ids.length });
  const path = `/blogg/${encodeURIComponent(slug ?? '')}`;

  if (!post) {
    const isMissing = !!data && !!slug;
    return (
      <Page title="Bloggen" description="Texter från Fotbollsliv om svensk herrfotboll." isFull={isMissing} isHidden={isMissing}>
        {isMissing ? (
          <Missing title="Inlägget finns inte" about="Det kan ha tagits bort, eller så är adressen felstavad." shirt="gone" isPage>
            <Button title="Alla inlägg" href="/blogg" style={styles.all} />
          </Missing>
        ) : error ? <ErrorState error={error} title="Inlägget gick inte att hämta" /> : <Loading title="Hämtar inlägget." />}
      </Page>
    );
  }

  const first = data!.teams[ids[0]];
  const wall = first ?? GREY_WALL;
  const isLong = post.title.length > LONG_TITLE;
  return (
    <Page
      title={post.title}
      description={post.excerpt}
      image={first && `/api/share/${first.team_id}.jpg`}
      facts={{
        '@type': 'BlogPosting', headline: post.title, description: post.excerpt, inLanguage: 'sv',
        datePublished: post.published_at ?? post.created_at, publisher: { '@type': 'Organization', name: 'Fotbollsliv' },
      }}
      isFull
    >
      <View style={css('team')}>
        <Wall of={wall} isTop style={[styles.wall, css('team-wall')]}>
          <Shirt of={first?.shirt ?? 'own'} shadow isFirst style={[styles.shirt, css('team-shirt')]} />
        </Wall>
        <Inner style={[styles.content, css('team-content')]}>
          <Title style={[styles.title, isLong && [styles.long, css('long-title')]]}>{post.title}</Title>
          <Text style={[text(16, 400, colors.muted, 1.5), styles.day]}>{[post.category, postDay(post)].filter(Boolean).join(', ')}</Text>
          <View style={css('text')}>
            {post.content.split(/\n+/).filter(Boolean).map((paragraph, i) => <Paragraph key={i}>{paragraph}</Paragraph>)}
          </View>
          {!!found?.teams.length && (
            <Part>
              <SectionTitle>Lagen i texten</SectionTitle>
              <TeamList teams={found.teams} testID="post-team" />
            </Part>
          )}
          <View style={[styles.buttons, css('actions')]}>
            <Button title="Dela texten" icon="share" onPress={async () => notify(await share(post.title, path))} style={styles.first} testID="share-btn" />
            <Button title="Alla inlägg" kind="light" href="/blogg" style={styles.button} testID="all-posts-btn" />
          </View>
        </Inner>
      </View>
    </Page>
  );
}

const styles = StyleSheet.create({
  all: { marginTop: 18 },
  wall: { height: vw(118, 540) },
  shirt: { position: 'absolute', left: '50%', top: 66, width: vw(116, 500), transform: [{ translateX: '-50%' }] },
  content: { paddingTop: 24 },
  title: { fontSize: vw(12.4, 49) },
  long: { fontSize: vw(9.6, 38) },
  day: { marginTop: 8 },
  buttons: { flexDirection: 'row', flexWrap: 'wrap', gap: 10, marginTop: 18 },
  first: { flexGrow: 1, flexBasis: '100%' },
  button: { flexGrow: 1 },
});
