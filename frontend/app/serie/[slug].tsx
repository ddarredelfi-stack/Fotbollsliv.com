import { router, useLocalSearchParams, type Href } from 'expo-router';
import React, { useEffect } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { DerbyList, GroupTop, kilometres, NoGroup, Places, Ways, whereItIs, type Way } from '../../components/Groups';
import { Later } from '../../components/Later';
import { Columns, Part } from '../../components/Layout';
import { Page } from '../../components/Page';
import { PlayerList } from '../../components/Players';
import { Cell, NameCell, Row, ShirtCell } from '../../components/Table';
import { spokenPlace } from '../../components/Teams';
import { Intro, SectionTitle, Spoken, Title } from '../../components/Texts';
import { useApi } from '../../lib/api';
import { capital, inWords, number, place, seriesInText, signed } from '../../lib/format';
import { hasNumber, teamPath, type Derby, type Player, type Team } from '../../lib/teams';
import { colors, css, text } from '../../lib/theme';

interface SeriesPage {
  slug: string;
  name: string;
  season: number;
  is_over: boolean;
  /** The teams meet in groups, so the order here is not the one in the series */
  is_in_groups: boolean;
  /** How many teams that have a number, in all of the series */
  total: number;
  teams: Team[];
  scorers: Player[];
  derbies: Derby[];
  /** The same series in every season, and the others in the latest one */
  years: { season: number; slug: string }[];
  others: { name: string; slug: string }[];
}

export async function generateStaticParams(): Promise<{ slug: string }[]> {
  if (process.env.EXPO_OS !== 'web') return [];
  const { default: pages } = await import('../../data/pages.json');
  return Object.keys(pages).filter((path) => path.startsWith('/series/')).map((path) => ({ slug: path.split('/')[2] }));
}

export default function SeriesScreen() {
  const { slug } = useLocalSearchParams<{ slug: string }>();
  const { data, error } = useApi<SeriesPage>(`/series/${encodeURIComponent(slug)}`);
  const found = data?.slug;
  useEffect(() => {
    if (found && found !== slug) router.replace(`/serie/${found}` as Href);
  }, [found, slug]);

  if (!data) {
    return (
      <NoGroup
        error={error}
        title="Serien"
        missing="Serien finns inte"
        about="Vi har serierna från Allsvenskan till division 2. I tabellen finns alla lagen."
      />
    );
  }

  const { name, season, is_over: isOver, is_in_groups: isInGroups, total, teams, scorers, derbies, years, others } = data;
  const inText = seriesInText(name);
  const [best] = teams;
  const hasBegun = best.matches_played > 0;
  const hasPlaces = hasBegun && !isInGroups;
  const lead = isInGroups ? `${isOver ? 'fick' : 'har'} flest poäng` : isOver ? 'vann serien' : 'leder serien';
  const first = `${best.team_name} ${lead} med ${best.points} poäng. Se var varje lag hamnar bland alla ${number(total)}.`;
  return (
    <Page
      title={`${name} ${season}: tabell${scorers.length ? ' och skytteliga' : ''}`}
      description={hasBegun
        ? `${isInGroups ? 'Alla' : isOver ? 'Sluttabellen för' : 'Tabellen för'} ${teams.length} lag i ${inText} ${season}. ${first}`
        : `De ${teams.length} lagen i ${inText} ${season}. Numren kommer när lagen har spelat sin första match.`}
      address={`/serie/${data.slug}`}
      facts={whereItIs(['/tabell', 'Supermaratontabellen'], `${name} ${season}`)}
    >
      <GroupTop team={best} label={isInGroups ? 'Flest poäng i serien' : isOver ? `Etta i serien ${season}` : 'Leder serien'}>
        <Title>{name.replace('Allsvenskan', 'All\u00adsvenskan')}</Title>
        <Intro>
          {isInGroups
            ? `Serien spelas i grupper. Här står alla ${teams.length} lag efter sina poäng, så det är inte seriens egen tabell.`
            : !hasBegun ? `Säsongen ${season} har inte börjat. Lagen får sina nummer efter sin första match.`
            : `${isOver ? `Slutställning ${season}` : `Ställningen ${season}`}. Numret på ryggen är lagets plats bland alla ${number(total)} lag.`}
        </Intro>
        {years.length > 1 && (
          <Ways
            ways={years.map((year): Way => [`/serie/${year.slug}`, `Säsongen ${year.season}`])}
            current={`/serie/${data.slug}`}
          />
        )}
        <Places teams={teams} total={total} />
      </GroupTop>

      <View role="table" aria-label={`${name} ${season}`} style={[styles.table, css('series')]} testID="series-table">
        <Row isHeader>
          {hasPlaces && <Cell column="position" isHeader isShown><Spoken>Plats i serien</Spoken></Cell>}
          <Cell column="shirt" isHeader isShown><Spoken>Plats bland alla lag</Spoken></Cell>
          <Cell column="name" isHeader isShown>Lag</Cell>
          <Cell column="matches" isHeader>Matcher</Cell>
          <Cell column="results" isHeader>V–O–F</Cell>
          <Cell column="goals" isHeader>Mål</Cell>
          <Cell column="small" isHeader>+/−</Cell>
          <Cell column="weighted" isHeader isShown isSorted>Poäng</Cell>
        </Row>
        {teams.map((team, i) => (
          <Row key={team.team_id} testID={`series-row-${i}`}>
            {hasPlaces && <Cell column="position" isShown>{i + 1}</Cell>}
            <ShirtCell of={team.shirt} label={spokenPlace(team)} />
            <NameCell href={teamPath(team.team_id)}>
              <Text style={[text(17, 700, colors.ink, 1.2), css('hover')]} numberOfLines={1}>{team.team_name}</Text>
              <Text style={text(14, 400, colors.muted)} numberOfLines={1}>
                {hasNumber(team) ? `${place(team.rank)} av alla lag` : 'Inget nummer än'}
              </Text>
            </NameCell>
            <Cell column="matches">{team.matches_played}</Cell>
            <Cell column="results">{team.wins}–{team.draws}–{team.losses}</Cell>
            <Cell column="goals">{team.goals_for}–{team.goals_against}</Cell>
            <Cell column="small">{signed(team.goal_difference)}</Cell>
            <Cell column="weighted" isShown>{team.points}</Cell>
          </Row>
        ))}
      </View>

      <Later>
        {!!(scorers.length || derbies.length) && (
          <Columns isEven>
            {!!scorers.length && (
              <Part>
                <SectionTitle>Skytteligan</SectionTitle>
                <PlayerList
                  players={scorers}
                  detail={(player) => player.team_name}
                  value={(player) => `${player.goals} mål`}
                  testID="series-scorer"
                />
              </Part>
            )}
            {!!derbies.length && (
              <Part>
                <SectionTitle
                  about={`${capital(inWords(derbies.length))} ${derbies.length === 1 ? 'möte' : 'möten'} med högst 15 km mellan lagen.`}
                  link={{ title: 'Alla derbyn', href: '/derbyn' }}
                >
                  Derbyn i serien
                </SectionTitle>
                <DerbyList derbies={derbies.slice(0, 6)} detail={(derby) => kilometres(derby.distance)} />
              </Part>
            )}
          </Columns>
        )}
        <Part>
          <SectionTitle>Fler serier</SectionTitle>
          <Ways ways={others.map((other): Way => [`/serie/${other.slug}`, other.name])} />
        </Part>
      </Later>
    </Page>
  );
}

const styles = StyleSheet.create({ table: { marginTop: 34 } });
