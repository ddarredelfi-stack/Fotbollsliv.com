import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Chip, Chips } from '../../components/Chips';
import { ErrorState } from '../../components/ErrorState';
import { NewsList, NewsPlaceholder, topAndRest, TopNews, type NewsAnswer } from '../../components/News';
import { Page } from '../../components/Page';
import { InlineLink } from '../../components/Press';
import { Select } from '../../components/Select';
import { Intro, Title } from '../../components/Texts';
import { useApi } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import { useChoice } from '../../lib/navigation';
import { colors, css, text } from '../../lib/theme';

const BESIDE = 5; // Next to the largest on a computer

export default function NewsScreen() {
  const [source, setSource] = useChoice('source');
  const [team, setTeam] = useChoice('lag');
  const { followed } = useAuth();
  const { data, error } = useApi<NewsAnswer>('/news');
  const isMine = team === 'mina';

  const items = (data?.items ?? []).filter((item) => (
    (!source || item.source === source) && (!team || item.teams.some((id) => (isMine ? followed.includes(id) : id === team)))
  ));
  const [top, rest] = topAndRest(items);
  const teams = Object.values(data?.teams ?? {}).map(({ team_id, team_name }): [string, string] => [team_id, team_name])
    .sort(([, a], [, b]) => a.localeCompare(b, 'sv'));

  return (
    <Page
      title="Fotbollsnyheter från Sverige"
      description="De senaste nyheterna om svenska herrlag från flera redaktioner, på ett ställe och uppdaterade hela dagen."
      isTab
    >
      <Title>Nyheter</Title>
      <Intro>Rubriker om lagen i tabellen. Klicka på en rubrik, så läser du hela artikeln hos källan.</Intro>
      <View style={styles.tools}>
        <Chips label="Välj nyheter">
          <Chip title="Alla nyheter" isOn={!isMine} onPress={() => setTeam(undefined)} testID="news-all" />
          <Chip title="Mina lag" isOn={isMine} onPress={() => setTeam('mina')} testID="news-mine" />
          <Select
            label="Lag"
            options={[['', 'Alla lag'], ...teams]}
            value={(!isMine && team) || ''}
            onChange={(id) => setTeam(id || undefined)}
            testID="news-team"
          />
          <Select
            label="Källa"
            options={[['', 'Alla källor'], ...(data?.sources ?? []).map(({ name }): [string, string] => [name, name])]}
            value={source ?? ''}
            onChange={(name) => setSource(name || undefined)}
            testID="news-filter"
          />
        </Chips>
      </View>
      {!data ? (error ? <ErrorState error={error} title="Nyheterna gick inte att hämta" /> : <NewsPlaceholder rows={BESIDE} isWide />) : (
        <View aria-live="polite">
          {top ? (
            <>
              <View style={[styles.first, css('news-first')]}>
                <TopNews item={top} teams={data.teams} level={2} testID="top-news" />
                <NewsList items={rest.slice(0, BESIDE)} teams={data.teams} testID="news-item" />
              </View>
              <NewsList items={rest.slice(BESIDE)} teams={data.teams} isWide testID="more-news-item" />
            </>
          ) : isMine && !followed.length ? (
            <Text style={[text(16, 400, colors.muted), styles.empty]}>
              Du följer inga lag än. <InlineLink href="/mitt-lag">Välj ett lag</InlineLink>, så samlas nyheterna här.
            </Text>
          ) : (
            <Text style={[text(16, 400, colors.muted), styles.empty]}>Inga nyheter just nu.</Text>
          )}
        </View>
      )}
    </Page>
  );
}

const styles = StyleSheet.create({
  tools: { marginTop: 18 },
  first: { marginTop: 14 },
  empty: { paddingVertical: 34 },
});
