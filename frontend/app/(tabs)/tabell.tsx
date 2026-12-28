import React, { useState } from 'react';
import { Platform, StyleSheet, Text, View, type StyleProp, type TextStyle } from 'react-native';
import { Chips } from '../../components/Chips';
import { ErrorState, Loading } from '../../components/ErrorState';
import { Later } from '../../components/Later';
import { Page } from '../../components/Page';
import { Button, Press, TextLink } from '../../components/Press';
import { MiniScarf } from '../../components/Scarf';
import { SearchField, useTeamSearch } from '../../components/Search';
import { Change } from '../../components/Teams';
import { Intro, Title } from '../../components/Texts';
import { useApiPages } from '../../lib/api';
import { divisionName, number, points, signed } from '../../lib/format';
import { useChoice } from '../../lib/navigation';
import { useDivisions, useSeason } from '../../lib/seasons';
import { teamPath, type Team } from '../../lib/teams';
import { colors, css, text } from '../../lib/theme';

interface TablePage {
  entries: Team[];
  total: number;
  page: number;
  total_pages: number;
}

const ROWS = 50; // At a time

export default function TableScreen() {
  const { season, chosen } = useSeason();
  const { divisions } = useDivisions(chosen);
  const [division, setDivision] = useChoice('division');
  const [search, setSearch] = useState('');
  // A phone does not have room for all columns at the same time
  const [showsMatches, setShowsMatches] = useState(false);

  const table = useApiPages<TablePage>('/marathon-table', { per_page: ROWS, division, season: chosen });
  const { found, error: searchError } = useTeamSearch(search, { season: chosen, division });
  const error = searchError ?? table.error;
  const teams = found?.results ?? table.data?.pages.flatMap((page) => page.entries) ?? [];
  const total = (found ?? table.data?.pages[0])?.total ?? 0;
  const left = found ? 0 : total - teams.length;
  const isLoading = !table.data && !found;

  return (
    <Page
      title={`Supermaratontabellen ${season}: alla svenska herrlag i en tabell`}
      description={`Plats för plats, från Allsvenskan till ${divisions.at(-1)?.toLowerCase() ?? 'division 2'}. Poängen viktas efter serien, så att alla lag går att jämföra.`}
      withSeasons
      isTab
    >
      <View style={styles.top}>
        <Title>Supermaratontabellen</Title>
        <Intro>
          Varje lags poäng gånger seriens vikt, så att alla går att jämföra. Det blir lagets viktade poäng (VP).
        </Intro>
        <TextLink title="Så räknar vi" href="/om" />
        <View style={[styles.tools, css('tools')]}>
          <SearchField value={search} onChange={setSearch} label="Sök lag" testID="team-search" />
          <Chips
            label="Serie"
            options={[[undefined, 'Alla'], ...divisions.map((name): [string, string] => [name, divisionName(name)])]}
            value={division}
            onChange={setDivision}
            testID="division"
          />
        </View>
        <View style={[styles.switch, css('narrow')]}>
          {[false, true].map((matches) => (
            <Press
              key={`${matches}`}
              style={[styles.half, matches === showsMatches && styles.chosen]}
              onPress={() => setShowsMatches(matches)}
              isOn={matches === showsMatches}
              testID={matches ? 'show-matches' : 'show-places'}
            >
              <Text style={text(15, matches === showsMatches ? 600 : 400)}>{matches ? 'Matcher' : 'Placering'}</Text>
            </Press>
          ))}
        </View>
      </View>

      {error && !teams.length ? <ErrorState error={error} /> : isLoading ? <Loading /> : (
        <View style={styles.list}>
          <Text style={text(14, 400, colors.muted)} aria-live="polite" testID="team-count">
            {found && total > teams.length ? `${number(total)} lag, de ${teams.length} första visas` : `${number(total)} lag`}
          </Text>
          <View role="table" aria-label={`Supermaratontabellen ${season}`}>
            <View role="row" style={[styles.row, styles.header, css('sticky')]}>
              <Cell isHeader style={styles.rank}>#</Cell>
              <Cell isHeader style={styles.team}>Lag</Cell>
              <Cell isHeader isWideOnly style={styles.series}>Serie</Cell>
              <Matches isOn={showsMatches} isHeader values={['S', 'V', 'O', 'F']} />
              <Cell isHeader isWideOnly style={styles.goals}>Mål</Cell>
              <Cell isHeader isWideOnly={!showsMatches} style={styles.difference}>+/−</Cell>
              <Cell isHeader isWideOnly size="small">P</Cell>
              <Cell isHeader isWideOnly={showsMatches} style={styles.change}>1 år</Cell>
              <Cell isHeader isWideOnly={showsMatches} size="points">VP</Cell>
            </View>
            <Later>
              {teams.map((team) => (
                <View role="row" key={team.team_id} style={[styles.row, styles.line, css('row')]} testID={`team-card-${team.rank}`}>
                  <Cell style={styles.rank} color={colors.muted}>{team.rank}</Cell>
                  <View role="cell" style={[styles.team, css('cell')]}>
                    {/* On the web the link covers all of the row */}
                    <Press href={teamPath(team.team_id, chosen)} style={[styles.link, css('stretched')]}>
                      <View style={showsMatches && css('wide')}>
                        <MiniScarf wool={team.colors} />
                      </View>
                      <View style={styles.name}>
                        <Text style={text(16, 600, colors.ink, 1.25)} numberOfLines={1}>{team.team_name}</Text>
                        <Text style={[text(13, 400, colors.muted, 1.25), css('narrow-text')]} numberOfLines={1}>
                          {divisionName(team.division)}
                        </Text>
                      </View>
                    </Press>
                  </View>
                  <Cell isWideOnly style={styles.series} color={colors.muted}>{divisionName(team.division)}</Cell>
                  <Matches isOn={showsMatches} values={[team.matches_played, team.wins, team.draws, team.losses]} />
                  <Cell isWideOnly style={styles.goals}>{team.goals_for}–{team.goals_against}</Cell>
                  <Cell isWideOnly={!showsMatches} style={styles.difference}>{signed(team.goal_difference)}</Cell>
                  <Cell isWideOnly size="small">{team.points}</Cell>
                  <Cell isWideOnly={showsMatches} style={styles.change}><Change team={team} /></Cell>
                  <Cell isWideOnly={showsMatches} size="points" weight={700}>{points(team.weighted_points)}</Cell>
                </View>
              ))}
            </Later>
          </View>
          {!teams.length && (
            <Text style={text(16, 400, colors.muted)}>
              {found ? 'Inget lag heter så.' : `Det finns inga lag att visa för säsongen ${season}.`}
            </Text>
          )}
          {left > 0 && (
            <Button
              title={table.isFetchingNextPage ? 'Hämtar …' : `Visa ${Math.min(ROWS, left)} lag till`}
              onPress={() => table.fetchNextPage()}
              disabled={table.isFetchingNextPage}
              style={styles.more}
              testID="more-teams-btn"
            />
          )}
        </View>
      )}
    </Page>
  );
}

interface CellProps {
  children: React.ReactNode;
  style?: StyleProp<TextStyle>;
  isHeader?: boolean;
  /** Not on a phone */
  isWideOnly?: boolean;
  /** A class in app/+html.tsx, for a column that is wider on a computer */
  size?: 'small' | 'points';
  color?: string;
  weight?: 400 | 700;
}

function Cell({ children, style, isHeader, isWideOnly, size, color = colors.ink, weight = 400 }: CellProps) {
  if (isWideOnly && Platform.OS !== 'web') return null;
  return (
    <Text
      role={(isHeader ? 'columnheader' : 'cell') as 'cell'}
      style={[
        isHeader ? text(13, 500, colors.muted) : text(15, weight, color),
        styles.cell,
        style,
        size && [styles[size], css(size)],
        isWideOnly && css('wide-text'),
      ]}
    >
      {children}
    </Text>
  );
}

function Matches({ values, isOn, isHeader }: { values: (number | string)[]; isOn: boolean; isHeader?: boolean }) {
  return values.map((value, i) => (
    <Cell key={i} isHeader={isHeader} isWideOnly={!isOn} size="small">{value}</Cell>
  ));
}

const styles = StyleSheet.create({
  top: { gap: 14 },
  tools: { gap: 14 },
  switch: { flexDirection: 'row', borderRadius: 12, padding: 3, backgroundColor: colors.surface },
  half: { flex: 1, minHeight: 44, alignItems: 'center', justifyContent: 'center', borderRadius: 10 },
  chosen: { backgroundColor: colors.white },
  list: { gap: 8, marginTop: -18 },
  row: { flexDirection: 'row', alignItems: 'center', minHeight: 54, gap: 8 },
  header: { minHeight: 36, backgroundColor: colors.white },
  line: { borderTopWidth: 1, borderTopColor: colors.line },
  cell: { textAlign: 'right', fontVariant: ['tabular-nums'] },
  rank: { width: 28, textAlign: 'left' },
  team: { flex: 1.6, minWidth: 0, textAlign: 'left' },
  link: { flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 52 },
  name: { flex: 1, minWidth: 0 },
  series: { flex: 1, textAlign: 'left' },
  small: { width: 24 },
  goals: { width: 64 },
  difference: { width: 36 },
  change: { width: 40 },
  points: { width: 52 },
  more: { alignSelf: 'center', marginTop: 12 },
});
