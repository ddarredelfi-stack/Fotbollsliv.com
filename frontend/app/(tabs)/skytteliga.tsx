import React, { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Chips } from '../../components/Chips';
import { ErrorState, Loading } from '../../components/ErrorState';
import { Later } from '../../components/Later';
import { Page } from '../../components/Page';
import { PlayerList } from '../../components/Players';
import { Press } from '../../components/Press';
import { RowScarf } from '../../components/Scarf';
import { SearchField } from '../../components/Search';
import { Intro, SectionTitle, Title } from '../../components/Texts';
import { useApi } from '../../lib/api';
import { divisionName, matches, number, points } from '../../lib/format';
import { useChoice } from '../../lib/navigation';
import { useDivisions, useSeason } from '../../lib/seasons';
import { teamPath, type Player } from '../../lib/teams';
import { bleed, colors, css, text } from '../../lib/theme';

const TOP = 3; // Those who get a scarf of their own

export default function ScorersScreen() {
  const { season, chosen } = useSeason();
  const { scorerDivisions } = useDivisions(chosen);
  const [division, setDivision] = useChoice('division');
  const [search, setSearch] = useState('');
  const { data, error } = useApi<{ players: Player[] }>('/top-scorers', { season: chosen }, { keepPrevious: true });

  const all = (data?.players ?? []).filter((player) => !division || player.division === division);
  const isSearching = !!search.trim();
  const found = all.filter((player) => matches(player.player_name, search) || matches(player.team_name, search));
  const top = isSearching ? [] : found.slice(0, TOP);
  const goals = found.reduce((sum, player) => sum + player.goals, 0);
  const teams = new Set(found.flatMap((player) => player.team_name.split('/'))).size;

  return (
    <Page
      title={`Skytteligan ${season}: de bästa målskyttarna i Sverige`}
      description="Målskyttar från Allsvenskan, Superettan och Ettan i samma skytteliga. Målen viktas efter serien, precis som poängen i tabellen."
      withSeasons
      isTab
    >
      <View style={styles.top}>
        <Title>Skytteligan</Title>
        <Intro>De främsta i varje serie, i en och samma lista. Ett mål är värt mer ju högre upp laget spelar.</Intro>
        <View style={[styles.tools, css('tools')]}>
          <SearchField value={search} onChange={setSearch} label="Sök spelare eller lag" testID="search-player" />
          <Chips
            label="Serie"
            options={[[undefined, 'Alla'], ...scorerDivisions.map((name): [string, string] => [name, divisionName(name)])]}
            value={division}
            onChange={setDivision}
            testID="division"
          />
        </View>
      </View>

      {!data ? (error ? <ErrorState error={error} /> : <Loading />) : (
        <View style={styles.list}>
          {!!top.length && (
            <View role="list" style={[bleed, styles.rows]}>
              {top.map((player) => (
                <View role="listitem" key={player.player_name}>
                  <Press
                    href={player.team_id ? teamPath(player.team_id, chosen) : undefined}
                    disabled={!player.team_id}
                    aria-label={`${player.rank}. ${player.player_name}, ${player.team_name}, ${player.goals} mål, ${points(player.weighted_goals)} viktade mål`}
                  >
                    <RowScarf
                      wool={player.colors}
                      place={player.rank}
                      name={player.player_name}
                      value={points(player.weighted_goals)}
                    />
                  </Press>
                </View>
              ))}
            </View>
          )}
          <Later>
            <SectionTitle note="viktade mål">
              {isSearching ? `${found.length} träff${found.length === 1 ? '' : 'ar'}` : 'Hela listan'}
            </SectionTitle>
            <PlayerList players={found} season={chosen} withGoals isLong testID="player" />
            {!found.length && (
              <Text style={text(16, 400, colors.muted)}>
                {isSearching
                  ? 'Ingen spelare och inget lag i skytteligan heter så.'
                  : `Det finns inga målskyttar att visa för säsongen ${season}.`}
              </Text>
            )}
          </Later>
          {!!found.length && (
            <Text style={text(14, 400, colors.muted)} testID="scorer-summary">
              {number(found.length)} {found.length === 1 ? 'skytt' : 'skyttar'} från {number(teams)} lag har gjort{' '}
              {number(goals)} mål.
            </Text>
          )}
        </View>
      )}
    </Page>
  );
}

const styles = StyleSheet.create({
  top: { gap: 14 },
  tools: { gap: 14 },
  list: { gap: 24, marginTop: -16 },
  rows: { gap: 5 },
});
