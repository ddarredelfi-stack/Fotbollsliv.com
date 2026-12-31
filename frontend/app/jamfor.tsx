import React, { useEffect, useState } from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';
import { ErrorState, Loading, Missing } from '../components/ErrorState';
import { Icon } from '../components/Icon';
import { Later } from '../components/Later';
import { Inner, Part } from '../components/Layout';
import { notify } from '../components/Notice';
import { Page } from '../components/Page';
import { Button, Press, RoundButton } from '../components/Press';
import { TeamSearch } from '../components/Search';
import { Shirt } from '../components/Shirt';
import { spokenPlace } from '../components/Teams';
import { Heading, SectionTitle, Spoken } from '../components/Texts';
import { Wall } from '../components/Wall';
import { useApi } from '../lib/api';
import { tellGoogle } from '../lib/consent';
import { errorStatus } from '../lib/errors';
import { divisionInText, inWords, number, places, points, signed } from '../lib/format';
import { useChoice, useWhenReady } from '../lib/navigation';
import { useSeason } from '../lib/seasons';
import { share } from '../lib/share';
import { comparePath, hasNumber, type Numbered, type TableAnswer, type Team } from '../lib/teams';
import { colors, css, heading, lightNumber, onWhite, text, vw } from '../lib/theme';

type Side = 0 | 1;

export default function CompareScreen() {
  const [first, setFirst] = useChoice('lag1');
  const [second, setSecond] = useChoice('lag2');
  const [before] = useChoice('preselect'); // Links from before have this instead of lag1
  const [choosing, setChoosing] = useState<Side>();
  const isReady = !!useWhenReady(true);
  const { latest } = useSeason();

  // The same two teams in the other order are not a new comparison
  const [team1, team2] = first && second && first !== second ? [first, second].sort() : [];
  useEffect(() => {
    if (team1) tellGoogle('compare_teams', { team1, team2 });
  }, [team1, team2]);

  // Until somebody has chosen there are two good teams from the same town, or else the first two in the table
  const { data: stats } = useApi<{ derby: Team[] }>('/stats');
  const { data: table } = useApi<TableAnswer>('/marathon-table', { per_page: 10 });
  const example = stats?.derby.length ? stats.derby : table?.entries.slice(0, 2) ?? [];
  const chosen = [first ?? before, second];
  const ids = chosen.map((id, i) => id ?? example.find((team) => team.team_id !== chosen[1 - i])?.team_id);
  if (!chosen[0] && !chosen[1]) ids.splice(0, 2, ...example.map((team) => team.team_id));

  const isExample = !chosen[0] && !chosen[1];
  const { data, error } = useApi<{ team1: Team; team2: Team; season: number }>(
    '/compare-teams', { team1: ids[0], team2: ids[1] }, { enabled: isReady && !!ids[0] && !!ids[1], keepPrevious: true }
  );
  const teams: [Team, Team] | undefined = data ? [data.team1, data.team2] : isExample && example.length === 2 ? [example[0], example[1]] : undefined;

  if (!teams) {
    const isMissing = errorStatus(error) === 404;
    return (
      <Page title="Jämför två lag" description={ABOUT} isFull={isMissing} isHidden={isMissing}>
        {isMissing ? (
          <Missing
            title="Lagen går inte att jämföra"
            about="De har inte varit med i tabellen samma år. Sök efter ett lag att börja med i stället."
            shirt="gone"
            isPage
          >
            <TeamSearch
              onPick={(team) => {
                setFirst(team.team_id);
                setSecond(undefined);
              }}
              style={styles.start}
              testID="missing-search"
            />
          </Missing>
        ) : error ? <ErrorState error={error} title="Lagen gick inte att jämföra" /> : <Loading title="Hämtar lagen." />}
      </Page>
    );
  }

  const change = (side: Side, team: Team) => {
    if (team.team_id === teams[1 - side].team_id) return notify('Välj två olika lag.');
    setChoosing(undefined);
    // Both, since the one that is already there may not be in the address
    setFirst(side ? teams[0].team_id : team.team_id);
    setSecond(side ? team.team_id : teams[1].team_id);
  };
  const swap = () => {
    setFirst(teams[1].team_id);
    setSecond(teams[0].team_id);
  };

  const [one, other] = teams;
  const title = `${one.short_name} mot ${other.short_name}`;
  // Two teams meet in the latest season that both have been in, so it can be an old one for a team that has left the table
  const year = data && latest && data.season !== latest ? data.season : undefined;
  const total = table ? ` bland ${number(table.total)} lag` : '';
  return (
    <Page title={isExample ? 'Jämför två lag' : title} description={ABOUT} isFull>
      <View role="region" aria-label="Lagen" style={[styles.versus, css('versus')]}>
        {teams.map((team, i) => (
          <Wall key={i} of={team} isTop={i ? 'right' : 'left'} style={styles.wall}>
            <Shirt of={team.shirt} shadow isFirst label={spokenPlace(team)} style={[styles.shirt, css('versus-shirt')]} />
            <View style={[styles.change, css('versus-button')]}>
              <Press
                style={[styles.button, css('white-button')]}
                onPress={() => setChoosing(choosing === i ? undefined : (i as Side))}
                aria-expanded={choosing === i}
                testID={`team-${i + 1}-change`}
              >
                <Text style={[text(15, 700, colors.ink, 1.2), styles.name, css('versus-name')]} numberOfLines={1}>
                  {team.short_name}<Spoken>, välj ett annat lag</Spoken>
                </Text>
                <Icon name="down" size={14} weight={3} />
              </Press>
            </View>
          </Wall>
        ))}
        <RoundButton icon="swap" kind="dark" aria-label="Byt plats på lagen" onPress={swap} style={[styles.swap, css('swap')]} testID="swap-btn" />
      </View>

      <Inner style={[styles.duel, css('duel')]}>
        {choosing !== undefined && (
          <TeamSearch
            key={choosing}
            label={`Sök laget som ska ersätta ${teams[choosing].team_name}`}
            placeholder={`Byt ut ${teams[choosing].short_name}`}
            button="Välj"
            season={year}
            onPick={(team) => change(choosing, team)}
            autoFocus
            style={[styles.search, css('duel-search')]}
            testID={`team-${choosing + 1}`}
          />
        )}
        <Heading level={1} size={vw(11, 44)} style={css('duel-title')}>{title}</Heading>
        {hasNumber(one) && hasNumber(other) ? (
          <>
            <Verdict one={one} other={other} year={year} />
            <Button
              title="Dela jämförelsen"
              icon="share"
              onPress={async () => notify(await share(
                `${one.team_name} ${year ? 'var' : 'är'} nummer ${one.rank} och ${other.team_name} nummer ${other.rank}${year ? ` i tabellen ${year}` : total}.`,
                comparePath(one.team_id, other.team_id)
              ))}
              style={[styles.share, css('duel-share')]}
              testID="share-btn"
            />
          </>
        ) : (
          // A team that is new in the table does not have an older season to compare
          <Text style={[text(21, 800, colors.ink, 1.25), styles.verdict, css('team-rank balance')]}>
            Lagen går att jämföra när båda har spelat sin första match.
          </Text>
        )}
        <Later>
          {hasNumber(one) && hasNumber(other) && <Numbers one={one} other={other} />}
          <Meetings one={one} />
        </Later>
      </Inner>
    </Page>
  );
}

const ABOUT =
  'Ställ två svenska herrlag mot varandra, även om de spelar i olika serier. Se vem som är bäst på poäng, vinster och mål.';

/** Who is before the other, and what it would have taken */
function Verdict({ one, other, year }: { one: Numbered; other: Numbered; year?: number }) {
  const [better, worse] = one.rank < other.rank ? [one, other] : [other, one];
  const missing = Math.floor((better.weighted_points - worse.weighted_points) / worse.multiplier) + 1;
  const isEqual = better.weighted_points === worse.weighted_points;
  return (
    <>
      <Text style={[text(21, 800, colors.ink, 1.25), styles.verdict, css('team-rank balance')]}>
        {better.team_name} {year ? 'var' : 'är'} {places(worse.rank - better.rank)} före {worse.team_name}{year && ` ${year}`}.
      </Text>
      <Text style={[text(16, 400, colors.muted, 1.45), styles.about]}>
        {isEqual
          ? 'Lagen har lika många viktade poäng.'
          : `Med ${inWords(missing)} poäng till i ${divisionInText(worse.division)} hade ${worse.short_name} gått om.`}
        {one.division !== other.division && ` Lagen ${year ? 'spelade' : 'spelar'} i olika serier, så poängen vägs med seriens vikt.`}
      </Text>
    </>
  );
}

interface Stat {
  title: string;
  value: (team: Team) => number;
  /** 1 if more is better, −1 if less is, and 0 if neither */
  best: 1 | 0 | -1;
  show?: (value: number) => string;
}

const perMatch = (team: Team, value: number) => (team.matches_played ? value / team.matches_played : 0);

const STATS: Stat[] = [
  { title: 'Viktade poäng', value: (team) => team.weighted_points, best: 1, show: points },
  { title: 'Poäng i serien', value: (team) => team.points, best: 1 },
  { title: 'Seriens vikt', value: (team) => team.multiplier, best: 1, show: points },
  { title: 'Vinster', value: (team) => team.wins, best: 1 },
  { title: 'Oavgjorda', value: (team) => team.draws, best: 0 },
  { title: 'Förluster', value: (team) => team.losses, best: -1 },
  { title: 'Gjorda mål', value: (team) => team.goals_for, best: 1 },
  { title: 'Insläppta mål', value: (team) => team.goals_against, best: -1 },
  { title: 'Målskillnad', value: (team) => team.goal_difference, best: 1, show: signed },
  { title: 'Andel vinster', value: (team) => Math.round(100 * perMatch(team, team.wins)), best: 1, show: (value) => `${value}\u00a0%` },
  { title: 'Mål per match', value: (team) => perMatch(team, team.goals_for), best: 1, show: (value) => value.toFixed(2).replace('.', ',') },
];

function Numbers({ one, other }: { one: Team; other: Team }) {
  return (
    <View role="table" aria-label={`${one.team_name} jämfört med ${other.team_name}`} style={styles.numbers} testID="comparison-results">
      <View role="row" style={styles.spoken}>
        <Spoken><span role="columnheader">{one.team_name}</span><span role="columnheader">Vad</span><span role="columnheader">{other.team_name}</span></Spoken>
      </View>
      {STATS.map(({ title, value, best, show = String }) => {
        const values = [value(one), value(other)];
        const most = Math.max(...values, 0.001);
        const cell = (team: Team, i: Side) => (
          <View role="cell" style={styles.cell}>
            <Text
              style={[
                (values[i] - values[1 - i]) * best > 0 ? heading(27, colors.ink, 1) : lightNumber(27),
                i > 0 && styles.last,
                css('duel-value'),
              ]}
            >
              {show(values[i])}
            </Text>
          </View>
        );
        const bar = (team: Team, i: Side) => (
          <View
            style={[
              styles.bar,
              i ? styles.rightBar : styles.leftBar,
              { width: `${(50 * Math.max(0, values[i])) / most}%`, backgroundColor: onWhite(team.wall) },
              css('duel-bar'),
            ]}
          />
        );
        return (
          <View role="row" key={title} style={[styles.row, css('duel-row')]}>
            {cell(one, 0)}
            <Text role="rowheader" style={[text(15, 650), css('duel-name')]}>{title}</Text>
            {cell(other, 1)}
            {bar(one, 0)}
            {bar(other, 1)}
          </View>
        );
      })}
    </View>
  );
}

/** Other teams to compare */
function Meetings({ one }: { one: Team }) {
  const { data: team } = useApi<{ neighbours: Team[]; nearby: Team[] }>(`/teams/${one.team_id}`);
  const { data: table } = useApi<TableAnswer>('/marathon-table', { per_page: 10 });
  const top: Team[] = table?.entries.filter(hasNumber) ?? [];
  // The one before it in the table, or the one after it if it is the first. It can have another place than in "one".
  const position = team?.neighbours.findIndex(({ team_id }) => team_id === one.team_id) ?? 0;
  const next = team?.neighbours[position ? position - 1 : 1];
  const third = top.filter(({ division }) => division === 'Allsvenskan')[2];
  const meetings = ([
    [one, team?.nearby[0], 'Närmast på kartan'],
    [one, next, 'Närmast i tabellen'],
    [top[0], top[1], 'Ettan mot tvåan'],
    [top.find(({ division }) => division === 'Superettan'), third, 'Superettans bästa mot trean i Allsvenskan'],
  ] as const).filter((meeting): meeting is [Team, Team, typeof meeting[2]] => !!meeting[0] && !!meeting[1]);
  if (!meetings.length) return null;
  return (
    <Part>
      <SectionTitle>Fler möten</SectionTitle>
      <View style={css('meetings')}>
        {meetings.map(([a, b, title]) => (
          <Press key={title} href={comparePath(a.team_id, b.team_id)} style={styles.meeting}>
            <Shirt of={a.shirt} size="row" style={styles.small} />
            <Shirt of={b.shirt} size="row" style={styles.small} />
            <View style={styles.meetingText}>
              <Text style={[text(16, 700, colors.ink, 1.25), css('hover')]}>{a.short_name} mot {b.short_name}</Text>
              <Text style={text(14, 400, colors.muted)}>{title}</Text>
            </View>
            <Icon name="next" size={18} weight={2.6} />
          </Press>
        ))}
      </View>
    </Part>
  );
}

const styles = StyleSheet.create({
  versus: { height: vw(104, 440), ...(Platform.OS !== 'web' && { flexDirection: 'row' }) },
  wall: { flex: 1 },
  shirt: { position: 'absolute', left: '50%', top: 72, width: vw(57, 250), transform: [{ translateX: '-50%' }] },
  change: { position: 'absolute', left: 10, right: 10, bottom: 12 },
  button: {
    minHeight: 46,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    paddingHorizontal: 14,
    borderRadius: 23,
    backgroundColor: colors.white,
  },
  name: { flexShrink: 1 },
  swap: {
    position: 'absolute', left: '50%', bottom: 66, transform: [{ translateX: '-50%' }], boxShadow: '0 0 0 4px #ffffff',
  },
  duel: { paddingTop: 24 },
  search: { marginBottom: 22 },
  start: { alignSelf: 'stretch', width: '100%', maxWidth: 460, marginTop: 20, marginHorizontal: 'auto' },
  verdict: { marginTop: 16 },
  about: { marginTop: 3 },
  share: { marginTop: 18 },
  numbers: { marginTop: 22 },
  spoken: { height: 0 },
  row: {
    flexDirection: 'row',
    alignItems: 'baseline',
    gap: 10,
    paddingTop: 14,
    paddingBottom: 29,
    borderBottomWidth: 1,
    borderBottomColor: colors.line,
  },
  cell: { flex: 1 },
  last: { textAlign: 'right' },
  bar: { position: 'absolute', bottom: 14, height: 8, minWidth: 3 },
  leftBar: { right: '50%', marginRight: 2, borderTopLeftRadius: 4, borderBottomLeftRadius: 4 },
  rightBar: { left: '50%', marginLeft: 2, borderTopRightRadius: 4, borderBottomRightRadius: 4 },
  meeting: {
    flexDirection: 'row', alignItems: 'center', gap: 8, minHeight: 68, borderBottomWidth: 1, borderBottomColor: colors.line,
  },
  small: { width: 50 },
  meetingText: { flex: 1, minWidth: 0 },
});
