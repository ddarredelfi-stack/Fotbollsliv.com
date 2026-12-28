import React, { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { ErrorState, Loading } from '../components/ErrorState';
import { Page } from '../components/Page';
import { Press } from '../components/Press';
import { Intro, Paragraph, Title } from '../components/Texts';
import { useApi } from '../lib/api';
import { colors, css, text } from '../lib/theme';

interface Post {
  id: string;
  title: string;
  excerpt: string;
  content: string;
  category: string;
  published_at: string | null;
  created_at: string;
}

export default function BlogScreen() {
  const [open, setOpen] = useState<string>();
  const { data, error } = useApi<{ posts: Post[] }>('/blog');

  return (
    <Page title="Bloggen" description="Krönikor och texter från Fotbollsliv om svensk herrfotboll, från Allsvenskan och nedåt.">
      <View style={[styles.top, css('text')]}>
        <Title>Bloggen</Title>
        <Intro>Texter från oss på Fotbollsliv.</Intro>
      </View>
      {!data ? (error ? <ErrorState error={error} /> : <Loading />) : (
        <View style={css('text')}>
          {data.posts.map((post) => {
            const isOpen = open === post.id;
            const date = new Date(post.published_at ?? post.created_at);
            return (
              <View key={post.id} style={styles.post}>
                <Text style={text(14, 400, colors.muted)}>
                  {[post.category, date.toLocaleDateString('sv-SE', { day: 'numeric', month: 'long', year: 'numeric' })]
                    .filter(Boolean).join(', ')}
                </Text>
                <View role="heading" aria-level={2}>
                  <Press
                    onPress={() => setOpen(isOpen ? undefined : post.id)}
                    aria-expanded={isOpen}
                    style={styles.title}
                    testID={`blog-post-${post.id}`}
                  >
                    <Text style={text(20, 700, colors.ink, 1.25)}>{post.title}</Text>
                  </Press>
                </View>
                {(isOpen ? post.content : post.excerpt).split(/\n+/).map((paragraph, i) => (
                  <Paragraph key={i}>{paragraph}</Paragraph>
                ))}
                {!isOpen && (
                  <Press onPress={() => setOpen(post.id)} style={styles.title} aria-label={`Läs hela ${post.title}`}>
                    <Text style={[text(16, 600), styles.underlined]}>Läs mer</Text>
                  </Press>
                )}
              </View>
            );
          })}
          {!data.posts.length && <Paragraph>Det finns inga inlägg än.</Paragraph>}
        </View>
      )}
    </Page>
  );
}

const styles = StyleSheet.create({
  top: { gap: 8 },
  post: { gap: 8, paddingVertical: 20, borderTopWidth: 1, borderTopColor: colors.line },
  title: { minHeight: 44, justifyContent: 'center', alignSelf: 'flex-start' },
  underlined: { textDecorationLine: 'underline' },
});
