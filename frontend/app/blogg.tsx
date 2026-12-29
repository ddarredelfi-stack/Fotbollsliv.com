import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Ads, PostCard, useAds, type BlogAnswer } from '../components/Blog';
import { ErrorState, Loading } from '../components/ErrorState';
import { Columns } from '../components/Layout';
import { Page } from '../components/Page';
import { Intro, Title } from '../components/Texts';
import { useApi } from '../lib/api';
import { colors, text } from '../lib/theme';

export default function BlogScreen() {
  const { data, error } = useApi<BlogAnswer>('/blog');
  const ads = useAds();
  const posts = data?.posts ?? [];

  return (
    <Page title="Bloggen" description="Krönikor och texter från Fotbollsliv om svensk herrfotboll, från Allsvenskan och nedåt.">
      <Title>Bloggen</Title>
      <Intro>Texter från oss på Fotbollsliv.</Intro>
      {!data ? (error ? <ErrorState error={error} title="Bloggen gick inte att hämta" /> : <Loading title="Hämtar bloggen." />) : (
        <View style={styles.posts}>
          {posts.length ? (
            <Columns style={styles.columns} isEven>
              {posts.map((post, i) => (
                <React.Fragment key={post.id}>
                  <PostCard post={post} teams={data.teams} level={2} testID={`blog-post-${post.id}`} />
                  {!i && !!ads.length && <View style={styles.columns}><Ads ads={ads} /></View>}
                </React.Fragment>
              ))}
            </Columns>
          ) : <Text style={text(16, 400, colors.muted)}>Det finns inga inlägg än.</Text>}
        </View>
      )}
    </Page>
  );
}

const styles = StyleSheet.create({
  posts: { paddingTop: 34 },
  columns: { gap: 44 },
});
