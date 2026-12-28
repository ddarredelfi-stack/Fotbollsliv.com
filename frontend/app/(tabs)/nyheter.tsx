import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Chips } from '../../components/Chips';
import { ErrorState, Loading } from '../../components/ErrorState';
import { NewsList, type Article } from '../../components/News';
import { Page } from '../../components/Page';
import { Intro, Title } from '../../components/Texts';
import { useApi } from '../../lib/api';
import { useChoice } from '../../lib/navigation';
import { colors, text } from '../../lib/theme';

export default function NewsScreen() {
  const [source, setSource] = useChoice('source');
  const { data, error } = useApi<{ items: Article[]; sources: { name: string }[]; cached_at: string }>('/news');
  const items = (data?.items ?? []).filter((item) => !source || item.source === source);

  return (
    <Page
      title="Fotbollsnyheter från Sverige"
      description="De senaste fotbollsnyheterna från flera svenska redaktioner, på ett ställe och uppdaterade hela dagen."
      isTab
    >
      <View style={styles.top}>
        <Title>Nyheter</Title>
        <Intro>Det senaste från flera svenska redaktioner. Varje länk går till artikeln hos dem.</Intro>
        {data && (
          <Chips
            label="Redaktion"
            options={[[undefined, 'Alla'], ...data.sources.map(({ name }): [string, string] => [name, name])]}
            value={source}
            onChange={setSource}
            testID="news-filter"
          />
        )}
      </View>
      {!data ? (error ? <ErrorState error={error} /> : <Loading />) : (
        <View style={styles.list}>
          <Text style={text(14, 400, colors.muted)} aria-live="polite">
            {items.length === 1 ? '1 artikel, hämtad' : `${items.length} artiklar, hämtade`}{' '}
            {new Date(data.cached_at).toLocaleTimeString('sv-SE', { hour: '2-digit', minute: '2-digit' })}
          </Text>
          <NewsList items={items} withSummary testID="news-item" />
          {!items.length && <Text style={text(16, 400, colors.muted)}>Det finns inga nyheter att visa just nu.</Text>}
        </View>
      )}
    </Page>
  );
}

const styles = StyleSheet.create({
  top: { gap: 14 },
  list: { gap: 6, marginTop: -18 },
});
