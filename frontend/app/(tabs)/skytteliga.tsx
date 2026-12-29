import React, { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Chip, Chips } from '../../components/Chips';
import { ErrorState, Loading } from '../../components/ErrorState';
import { Later } from '../../components/Later';
import { Page } from '../../components/Page';
import { Podium } from '../../components/Players';
import { FilterField } from '../../components/Search';
import { Select } from '../../components/Select';
import { Cell, NameCell, Row, ShirtCell } from '../../components/Table';
import { spokenPlace } from '../../components/Teams';
import { Intro, Spoken, Title } from '../../components/Texts';
import { useApi } from '../../lib/api';
import { divisionName, number, plain, points } from '../../lib/format';
import { useChoice } from '../../lib/navigation';
import { useDivisions, useSeason } from '../../lib/seasons';
import { teamPath, type Player } from '../../lib/teams';
import { colors, css, text } from '../../lib/theme';

export default function ScorersScreen() {
  const { season, chosen, seasons, choose } = useSeason();
  const { scorerDivisions } = useDivisions(chosen);
  const [division, setDivision] = useChoice('division');
  const [search, setSearch] = useState('');
  const { data, error } = useApi<{ players: Player[] }>('/top-scorers', { season: chosen }, { keepPrevious: true });

  const all = data?.players ?? [];
  const words = plain(search);
  const players = all.filter((player) => (
    (!division || player.division === division) && plain(`${player.player_name} ${player.team_name}`).includes(words)
  ));

  return (
    <Page
      title={`Skytteligan ${season}: de bästa målskyttarna i Sverige`}
      description="Målskyttar från Allsvenskan, Superettan och Ettan i samma skytteliga. Målen viktas efter serien, precis som poängen i tabellen."
      isTab
    >
      <Title>Skytteligan</Title>
      <Intro>
        Målen gånger seriens vikt, så att skyttar i olika serier går att jämföra. Numret på ryggen är spelarens plats i
        skytteligan.
      </Intro>

      {!data ? (error ? <ErrorState error={error} title="Skytteligan gick inte att hämta" /> : <Loading title="Hämtar skytteligan." />) : (
        <>
          {!chosen && <Podium players={all.slice(0, 3)} level={2} testID="podium" />}
          <View style={[styles.tools, css('tools')]}>
            <FilterField label="Sök spelare eller lag" value={search} onChange={setSearch} testID="search-player" />
            <Chips label="Välj säsong och serie">
              <Select
                label="Säsong"
                options={seasons.map((year) => [`${year}`, `Säsongen ${year}`])}
                value={`${season}`}
                onChange={(year) => choose(Number(year))}
                testID="season-picker"
              />
              <Chip title="Alla serier" isOn={!division} onPress={() => setDivision(undefined)} testID="division-all" />
              {scorerDivisions.map((name) => (
                <Chip
                  key={name}
                  title={divisionName(name)}
                  isOn={division === name}
                  onPress={() => setDivision(name)}
                  testID={`division-${name}`}
                />
              ))}
            </Chips>
          </View>
          <Text style={[text(16, 400, colors.muted), styles.count]} aria-live="polite" testID="scorer-summary">
            {players.length === all.length
              ? `De ${number(all.length)} bästa skyttarna, säsongen ${season}`
              : `${number(players.length)} av ${number(all.length)} spelare`}
          </Text>
          {players.length ? (
            <View role="table" aria-label={`Skytteligan ${season}`} style={styles.table}>
              <Row isHeader>
                <Cell column="shirt" isHeader isShown><Spoken>Plats</Spoken></Cell>
                <Cell column="name" isHeader isShown>Spelare</Cell>
                <Cell column="text" isHeader>Lag</Cell>
                <Cell column="text" isHeader>Serie</Cell>
                <Cell column="small" isHeader>Mål</Cell>
                <Cell column="small" isHeader>Vikt</Cell>
                <Cell column="weighted" isHeader isShown isSorted>Viktade mål</Cell>
              </Row>
              <Later>
                {players.map((player, i) => (
                  <Row key={`${player.player_name} ${player.team_name}`} testID={`player-${i}`}>
                    <ShirtCell of={player.shirt} label={spokenPlace(player)} />
                    <NameCell href={player.team_id ? teamPath(player.team_id) : undefined}>
                      <Text style={[text(17, 700, colors.ink, 1.2), css('hover')]} numberOfLines={1}>{player.player_name}</Text>
                      <Text style={[text(14, 400, colors.muted), css('narrow-text')]} numberOfLines={1}>
                        {player.team_name}, {player.goals} mål
                      </Text>
                    </NameCell>
                    <Cell column="text">{player.team_name}</Cell>
                    <Cell column="text">{divisionName(player.division)}</Cell>
                    <Cell column="small">{player.goals}</Cell>
                    <Cell column="small">{points(player.multiplier)}</Cell>
                    <Cell column="weighted" isShown>{points(player.weighted_goals)}</Cell>
                  </Row>
                ))}
              </Later>
            </View>
          ) : (
            <Text style={[text(16, 400, colors.muted), styles.empty]}>
              {words ? 'Ingen spelare eller lag heter så.' : 'Inga målskyttar att visa.'}
            </Text>
          )}
        </>
      )}
    </Page>
  );
}

const styles = StyleSheet.create({
  tools: { gap: 12, marginTop: 36 },
  count: { marginTop: 12 },
  table: { marginTop: 8 },
  empty: { paddingVertical: 34 },
});
