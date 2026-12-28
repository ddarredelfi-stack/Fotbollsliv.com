import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { ErrorState, Loading } from '../components/ErrorState';
import { Columns } from '../components/Layout';
import { Page } from '../components/Page';
import { Press, TextLink } from '../components/Press';
import { MiniScarf, RowScarf, type Wool } from '../components/Scarf';
import { TeamSearch } from '../components/Search';
import { Intro, SectionTitle, Title } from '../components/Texts';
import { useApi } from '../lib/api';
import { divisionName, number, points, signed } from '../lib/format';
import { useChoice } from '../lib/navigation';
import { useSeason } from '../lib/seasons';
import { teamPath, type Team } from '../lib/teams';
import { bleed, colors, text } from '../lib/theme';

export default function CompareScreen() {
  const { chosen, season } = useSeason();
  const [first, setFirst] = useChoice('lag1');
  const [second, setSecond] = useChoice('lag2');
  const [before, setBefore] = useChoice('preselect'); // Links from before have this instead of lag1
  const one = first ?? before;

  const isBoth = !!one && !!second;
  const { data, error } = useApi<{ team1: Team; team2: Team }>(
    '/compare-teams', { team1: one, team2: second, season: chosen }, { enabled: isBoth, keepPrevious: true }
  );

  return (
    <Page
      title={data && isBoth ? `${data.team1.team_name} mot ${data.team2.team_name}` : 'Jämför två lag'}
      description="Ställ två svenska herrlag mot varandra, även om de spelar i olika serier. Se vem som är bäst på poäng, vinster och mål."
      withSeasons
    >
      <View style={styles.top}>
        <Title>Jämför två lag</Title>
        <Intro>De behöver inte spela i samma serie.</Intro>
      </View>
      <Columns style={styles.pickers}>
        <Picker
          title="Första laget"
          teamId={one}
          season={chosen}
          testID="team-1"
          onChange={(teamId) => {
            if (before) setBefore(undefined);
            setFirst(teamId);
          }}
        />
        <Picker title="Andra laget" teamId={second} season={chosen} testID="team-2" onChange={setSecond} />
      </Columns>
      {isBoth && (error ? <ErrorState error={error} /> : data ? <Result {...data} season={chosen} /> : <Loading />)}
      {!isBoth && <Text style={text(16, 400, colors.muted)}>Välj två lag, så visas säsongen {season} för båda.</Text>}
    </Page>
  );
}

function Picker({ title, teamId, season, onChange, testID }: {
  title: string; teamId?: string; season?: number; onChange: (teamId?: string) => void; testID: string;
}) {
  const { data } = useApi<{ team: Team }>('/team', { name: teamId, season }, { enabled: !!teamId });
  return (
    <View style={styles.picker}>
      <SectionTitle>{title}</SectionTitle>
      {!teamId ? (
        <TeamSearch label="Sök lag" season={season} onPick={(team) => onChange(team.team_id)} testID={testID} />
      ) : (
        <View style={styles.picked}>
          {data && <MiniScarf wool={data.team.colors} />}
          <View style={styles.name}>
            <Text style={text(17, 600, colors.ink, 1.25)}>{data?.team.team_name ?? teamId}</Text>
            {data && <Text style={text(14, 400, colors.muted)}>{divisionName(data.team.division)}</Text>}
          </View>
          <Press style={styles.change} onPress={() => onChange(undefined)} aria-label={`Byt ut ${title.toLowerCase()}`} testID={`${testID}-change`}>
            <Text style={[text(15, 600), styles.underlined]}>Byt</Text>
          </Press>
        </View>
      )}
    </View>
  );
}

/** What to compare: what to show, and the number that says who is best. A lower number is better if there is a minus. */
const STATS: [string, (team: Team) => string, (team: Team) => number][] = [
  ['Viktade poäng', (t) => points(t.weighted_points), (t) => t.weighted_points],
  ['Poäng i serien', (t) => `${t.points}`, (t) => t.points],
  ['Seriens vikt', (t) => number(t.multiplier), () => 0],
  ['Matcher', (t) => `${t.matches_played}`, () => 0],
  ['Vinster', (t) => `${t.wins}`, (t) => t.wins],
  ['Oavgjorda', (t) => `${t.draws}`, () => 0],
  ['Förluster', (t) => `${t.losses}`, (t) => -t.losses],
  ['Gjorda mål', (t) => `${t.goals_for}`, (t) => t.goals_for],
  ['Insläppta mål', (t) => `${t.goals_against}`, (t) => -t.goals_against],
  ['Målskillnad', (t) => signed(t.goal_difference), (t) => t.goal_difference],
];

function Result({ team1, team2, season }: { team1: Team; team2: Team; season?: number }) {
  const share = (team: Team) => (team.matches_played ? Math.round((100 * team.wins) / team.matches_played) : 0);
  return (
    <View style={styles.result} testID="comparison-results">
      <View style={[bleed, styles.scarves]}>
        {[team1, team2].map((team, i) => (
          <Press
            key={i}
            href={teamPath(team.team_id, season)}
            aria-label={`${team.team_name}, plats ${team.rank} i Sverige, ${points(team.weighted_points)} viktade poäng`}
          >
            <RowScarf wool={team.colors} place={team.rank} name={team.team_name} value={points(team.weighted_points)} />
          </Press>
        ))}
      </View>

      <View role="table" aria-label={`${team1.team_name} och ${team2.team_name}`}>
        <View role="row" style={styles.row}>
          <Text role={'columnheader' as 'cell'} style={[text(14, 600), styles.value]}>{team1.team_name}</Text>
          <View role="cell" style={styles.stat} />
          <Text role={'columnheader' as 'cell'} style={[text(14, 600), styles.value]}>{team2.team_name}</Text>
        </View>
        {STATS.map(([title, show, rate]) => (
          <View role="row" key={title} style={[styles.row, styles.line]}>
            <Value isBest={rate(team1) > rate(team2)}>{show(team1)}</Value>
            <Text role={'rowheader' as 'cell'} style={[text(15, 400, colors.muted), styles.stat]}>{title}</Text>
            <Value isBest={rate(team2) > rate(team1)}>{show(team2)}</Value>
          </View>
        ))}
      </View>

      <View style={styles.shares}>
        <SectionTitle>Andel vinster</SectionTitle>
        <Share team={team1} percent={share(team1)} wool={team1.colors} />
        <Share team={team2} percent={share(team2)} wool={team2.colors} />
      </View>
      <TextLink title="Så räknar vi" href="/om" />
    </View>
  );
}

function Value({ isBest, children }: { isBest: boolean; children: string }) {
  return (
    <View role="cell" style={styles.value}>
      <Text style={[text(18, isBest ? 700 : 400), styles.number, isBest && styles.best]}>{children}</Text>
    </View>
  );
}

function Share({ team, percent, wool }: { team: Team; percent: number; wool: Wool }) {
  return (
    <View style={styles.share}>
      <View style={styles.shareTitle}>
        <Text style={text(15)}>{team.team_name}</Text>
        <Text style={text(15, 600)}>{percent} %</Text>
      </View>
      <View style={styles.bar}>
        <View style={[styles.wins, { width: `${percent}%`, backgroundColor: wool[0] }]} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  top: { gap: 8 },
  pickers: { gap: 24 },
  picker: { gap: 4 },
  picked: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    minHeight: 64,
    paddingLeft: 16,
    borderRadius: 20,
    backgroundColor: colors.surface,
  },
  name: { flex: 1, minWidth: 0 },
  change: { minHeight: 48, paddingHorizontal: 18, justifyContent: 'center' },
  underlined: { textDecorationLine: 'underline' },
  result: { gap: 28 },
  scarves: { gap: 5 },
  row: { flexDirection: 'row', alignItems: 'center', minHeight: 48, gap: 8 },
  line: { borderTopWidth: 1, borderTopColor: colors.line },
  stat: { flex: 1.2, textAlign: 'center' },
  value: { flex: 1, alignItems: 'center', textAlign: 'center' },
  number: { minWidth: 72, paddingVertical: 3, textAlign: 'center', fontVariant: ['tabular-nums'], borderRadius: 16 },
  best: { backgroundColor: colors.surface },
  shares: { gap: 12 },
  share: { gap: 4 },
  shareTitle: { flexDirection: 'row', justifyContent: 'space-between' },
  bar: { height: 14, borderRadius: 7, overflow: 'hidden', backgroundColor: colors.surface },
  wins: { height: '100%', borderRadius: 7, borderWidth: 1, borderColor: colors.edge },
});
