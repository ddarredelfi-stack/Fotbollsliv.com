import React, { memo, useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Chip, Chips, Switcher } from '../../components/Chips';
import { ErrorState, Loading } from '../../components/ErrorState';
import { Later } from '../../components/Later';
import { Part } from '../../components/Layout';
import { Page } from '../../components/Page';
import { TeamSearch } from '../../components/Search';
import { Select } from '../../components/Select';
import { Cell, NameCell, Row, ShirtCell } from '../../components/Table';
import { Change, hasChanges, LockerRoom, spokenPlace, TeamName } from '../../components/Teams';
import { Intro, SectionTitle, Spoken, Title } from '../../components/Texts';
import { useApi } from '../../lib/api';
import { tellGoogle } from '../../lib/consent';
import {
  aboutTheArrow, capital, countyName, divisionInText, divisionName, inWords, number, place, points, signed, whatTheyWaitFor,
} from '../../lib/format';
import { useChoice, useLinkedPart, useToday, useWhenReady } from '../../lib/navigation';
import { useDivisions, useSeason } from '../../lib/seasons';
import { hasNumber, teamPath, type Start, type TableAnswer, type Team } from '../../lib/teams';
import { colors, css, text } from '../../lib/theme';

/** The numbers that a phone can show, one at a time */
type Column = 'weighted' | 'results' | 'goals' | 'points';

const COLUMNS: [Column, string][] = [['weighted', 'Viktade'], ['results', 'V–O–F'], ['goals', 'Mål'], ['points', 'Poäng']];

export default function TableScreen() {
  const { season, chosen, seasons, choose } = useSeason();
  const { divisions } = useDivisions(chosen);
  const [division, setDivision] = useChoice('division');
  const [county, setCounty] = useChoice('lan');
  const [view, setView] = useChoice('vy');
  const [column, setColumn] = useState<Column>('weighted');

  useEffect(() => {
    const season = chosen ? `${chosen}` : undefined;
    if (season || division || county) tellGoogle('filter_table', { season, division, county });
  }, [chosen, division, county]);

  // The first rows are in the page from the start, and the others come when it is on the screen
  const isReady = !!useWhenReady(true);
  const { data, error } = useApi<TableAnswer>(
    '/marathon-table', { per_page: isReady ? 200 : 50, season: chosen }, { enabled: isReady, keepPrevious: true }
  );
  const all = data?.entries ?? [];
  const total = data ? data.total + data.waiting : 0;
  const isComplete = all.length >= total;
  const teams = all.filter((team) => (!division || team.division === division) && (!county || team.county === county));
  const isFiltered = teams.length < all.length;
  const numbered = teams.filter(hasNumber);
  const waiting = teams.filter((team) => !hasNumber(team));

  const counties = [...new Set(all.map((team) => team.county))].filter(Boolean)
    .map((name): [string, string] => [name, countyName(name)]).sort(([, a], [, b]) => a.localeCompare(b, 'sv'));

  return (
    <Page
      title={`Supermaratontabellen ${season}: alla svenska herrlag i en tabell`}
      description={`Plats för plats, från Allsvenskan till ${divisionInText(divisions.at(-1) ?? 'Division 2')}. Poängen viktas efter serien, så att alla lag går att jämföra.`}
      isTab
    >
      <Title>{'Super\u00admaraton\u00adtabellen'}</Title>
      <Intro>Varje lags poäng gånger seriens vikt. Numret på ryggen är platsen.</Intro>
      <View style={[styles.tools, css('tools')]}>
        <TeamSearch label="Sök lag eller ort i tabellen" season={chosen} isLow testID="team-search" />
        <Switcher
          label="Välj vy"
          options={[['list', 'Lista'], ['rum', 'Omklädningsrummet']]}
          value={view === 'rum' ? 'rum' : 'list'}
          onChange={(value) => setView(value === 'rum' ? value : undefined)}
          testID="view"
        />
        <Chips label="Välj säsong, serie och län">
          <Select
            label="Säsong"
            options={seasons.map((year) => [`${year}`, `Säsongen ${year}`])}
            value={`${season}`}
            onChange={(year) => choose(Number(year))}
            testID="season-picker"
          />
          <Chip title="Alla serier" isOn={!division} onPress={() => setDivision(undefined)} testID="division-all" />
          {divisions.map((name) => (
            <Chip
              key={name}
              title={divisionName(name)}
              isOn={division === name}
              onPress={() => setDivision(name)}
              testID={`division-${name}`}
            />
          ))}
          <Select
            label="Län"
            options={[['', 'Alla län'], ...counties]}
            value={county ?? ''}
            onChange={(name) => setCounty(name || undefined)}
            testID="county-picker"
          />
        </Chips>
      </View>

      {!data || (isFiltered && !isComplete) ? (
        error ? <ErrorState error={error} title="Tabellen gick inte att hämta" /> : <Loading title="Hämtar tabellen." />
      ) : (
        <>
          <Text style={[text(16, 400, colors.muted), styles.count]} aria-live="polite" testID="team-count">
            {data.waiting && !isFiltered
              ? `${number(data.total)} av ${number(total)} lag har börjat säsongen ${data.season}`
              : `${isFiltered ? `${number(teams.length)} av ` : ''}${number(total)} lag, ${data.is_over ? 'slutställning' : 'säsongen'} ${data.season}`}
            {/* On a computer the column has a heading */}
            {view !== 'rum' && hasChanges(numbered) && <Text style={css('narrow-text')}>. {aboutTheArrow(data)}</Text>}
          </Text>
          {!teams.length ? (
            <Text style={[text(16, 400, colors.muted), styles.empty]}>
              {county && division ? 'Inga lag i den serien i det länet.' : 'Inga lag att visa.'}
            </Text>
          ) : !!numbered.length && (view === 'rum' ? (
            <LockerRoom teams={numbered} testID="locker" />
          ) : (
            <Table teams={numbered} answer={data} column={column} onColumn={setColumn} />
          ))}
          {/* They are last in the answer. The start can be about another series than the one that is chosen. */}
          {!!waiting.length && isComplete && (
            <Waiting teams={waiting} season={data.season} start={isFiltered ? null : data.start} isRoom={view === 'rum'} />
          )}
        </>
      )}
    </Page>
  );
}

function Table({ teams, answer, column, onColumn }: {
  teams: Team[]; answer: TableAnswer; column: Column; onColumn: (column: Column) => void;
}) {
  const isCompared = hasChanges(teams);
  return (
    <View role="table" aria-label={`Supermaratontabellen ${answer.season}`} style={styles.table}>
      <Row isHeader>
        <Cell column="shirt" isHeader isShown><Spoken>Plats</Spoken></Cell>
        <Cell column="name" isHeader isShown>Lag</Cell>
        <Cell column="text" isHeader>Län</Cell>
        <Cell column="matches" isHeader isLess>Matcher</Cell>
        <Cell column="results" isHeader>V–O–F</Cell>
        <Cell column="goals" isHeader>Mål</Cell>
        <Cell column="small" isHeader isLess>+/−</Cell>
        <Cell column="small" isHeader>Poäng</Cell>
        <Cell column="small" isHeader isLess>Vikt</Cell>
        <Cell column="weighted" isHeader isSorted>Viktade poäng</Cell>
        <View role="columnheader" style={css('narrow')}>
          <Select
            label="Välj kolumn"
            options={COLUMNS}
            value={column}
            onChange={(value) => onColumn(value as Column)}
            isPlain
            testID="column-picker"
          />
        </View>
        {isCompared && (
          <Cell column="change" isHeader isShown isSpoken>{answer.is_over ? `Mot ${answer.season - 1}` : 'På en vecka'}</Cell>
        )}
      </Row>
      <Later>
        {teams.map((team) => <TeamRow key={team.team_id} team={team} column={column} isCompared={isCompared} />)}
      </Later>
    </View>
  );
}

const TeamRow = memo(function TeamRow({ team, column, isCompared }: { team: Team; column: Column; isCompared: boolean }) {
  return (
    <Row testID={`team-card-${team.rank}`}>
      <ShirtCell of={team.shirt} label={spokenPlace(team)} />
      <NameCell href={teamPath(team.team_id)}><TeamName team={team} /></NameCell>
      <Cell column="text">{countyName(team.county)}</Cell>
      <Cell column="matches" isLess>{team.matches_played}</Cell>
      <Cell column="results" isShown={column === 'results'}>{team.wins}–{team.draws}–{team.losses}</Cell>
      <Cell column="goals" isShown={column === 'goals'} note={signed(team.goal_difference)}>
        {team.goals_for}–{team.goals_against}
      </Cell>
      <Cell column="small" isLess>{signed(team.goal_difference)}</Cell>
      <Cell column="small" isShown={column === 'points'} note={`× ${points(team.multiplier)}`}>{team.points}</Cell>
      <Cell column="small" isLess>{points(team.multiplier)}</Cell>
      <Cell column="weighted" isShown={column === 'weighted'}>{points(team.weighted_points)}</Cell>
      {isCompared && <View role="cell" style={[styles.change, css('change-column')]}><Change team={team} /></View>}
    </Row>
  );
});

/** The teams that have not played yet, in the order of last year. The start page has a link to them. */
function Waiting({ teams, season, start, isRoom }: { teams: Team[]; season: number; start: Start | null; isRoom: boolean }) {
  const title = `${capital(inWords(teams.length))} lag väntar på sitt nummer`;
  const today = useToday();
  useLinkedPart('vantar');
  return (
    <View id="vantar" role="region" aria-label={title} tabIndex={-1}>
      <Part>
        <SectionTitle about={whatTheyWaitFor(start, today)}>{title}</SectionTitle>
        {isRoom ? <LockerRoom teams={teams} testID="waiting-locker" /> : (
          <View role="table" aria-label={title} style={styles.table}>
            <Row isHeader>
              <Cell column="shirt" isHeader isShown><Spoken>Tröja</Spoken></Cell>
              <Cell column="name" isHeader isShown>Lag</Cell>
              <Cell column="text" isHeader>Län</Cell>
              <Cell column="weighted" isHeader isShown>Plats {season - 1}</Cell>
            </Row>
            {teams.map((team) => (
              <Row key={team.team_id} testID={`waiting-${team.team_id}`}>
                <ShirtCell of={team.shirt} label={spokenPlace(team)} />
                <NameCell href={teamPath(team.team_id)}><TeamName team={team} /></NameCell>
                <Cell column="text">{countyName(team.county)}</Cell>
                <Cell column="weighted" isShown>{team.last_year ? place(team.last_year) : 'Ny'}</Cell>
              </Row>
            ))}
          </View>
        )}
      </Part>
    </View>
  );
}

const styles = StyleSheet.create({
  tools: { gap: 12, marginTop: 18 },
  count: { marginTop: 12 },
  empty: { paddingVertical: 34 },
  table: { marginTop: 8 },
  change: { width: 48 },
});
