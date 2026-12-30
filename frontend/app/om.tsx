import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Later } from '../components/Later';
import { Columns, Part } from '../components/Layout';
import { Page } from '../components/Page';
import { Button, InlineLink } from '../components/Press';
import { Shirt } from '../components/Shirt';
import { Sum } from '../components/Sum';
import { spokenPlace } from '../components/Teams';
import { Intro, Paragraph, SectionTitle, Title } from '../components/Texts';
import { Wall } from '../components/Wall';
import { useApi } from '../lib/api';
import { divisionName, number, points } from '../lib/format';
import { useDivisions, useSeason } from '../lib/seasons';
import type { TableAnswer } from '../lib/teams';
import { colors, css, text } from '../lib/theme';

interface Stats {
  division_counts: Record<string, number>;
  /** The addresses of what the results come from */
  sources: string[];
}

export default function AboutScreen() {
  const { latest: season } = useSeason();
  const { multipliers } = useDivisions();
  const { data: stats } = useApi<Stats>('/stats');
  const { data: table } = useApi<TableAnswer>('/marathon-table', { per_page: 10 });

  return (
    <Page
      title="Så räknar vi"
      description="Så blir alla svenska herrlag jämförbara: poängen gånger seriens vikt. Här står vikterna, vilka serier som är med och varifrån resultaten kommer."
    >
      <Title>Så räknar vi</Title>
      <Intro>Alla svenska herrlag i en gemensam tabell, vilken serie de än spelar i.</Intro>
      {!!table?.entries.length && <Counting table={table} />}

      <Later>
        <Columns isEven>
          <Part>
            <View style={css('text')}>
              <SectionTitle>Seriens vikt</SectionTitle>
              <Paragraph>
                Ett lag får poäng som i en vanlig serie: tre för en vinst och en för oavgjort. Sedan multiplicerar vi med
                seriens vikt, eftersom motståndet är tuffare högre upp.
              </Paragraph>
              <Paragraph>
                Skillnaderna är måttliga. Ett lag som dominerar i Ettan kan gå förbi ett lag i mitten av Allsvenskan.
              </Paragraph>
            </View>
          </Part>
          <Part><Weights weights={multipliers} counts={stats?.division_counts ?? {}} /></Part>
        </Columns>

        <Columns isEven>
          <View>
            <Part>
              <View style={css('text')}>
                <SectionTitle>Numret och pilen</SectionTitle>
                <Paragraph>
                  Ett lag får sitt nummer när det har spelat säsongens första match. Till dess hänger tröjan utan nummer.
                </Paragraph>
                <Paragraph>
                  Pilen visar hur många platser laget har flyttat sig på en vecka. När säsongen är slut jämför den med året
                  före, och då är numret lagets slutliga plats.
                </Paragraph>
              </View>
            </Part>
            <Part>
              <View style={css('text')}>
                <SectionTitle>Varför?</SectionTitle>
                <Paragraph>
                  Alla klubbar förtjänar en plats på kartan, både storlagen i Allsvenskan och klubben där du bor. Fotboll är
                  mer än toppen av pyramiden. I en gemensam tabell syns också laget som vinner nästan allt i division 2.
                </Paragraph>
              </View>
            </Part>
          </View>
          <Part>
            <View style={css('text')}>
              <SectionTitle>Källor</SectionTitle>
              {!!stats?.sources.length && (
                <Paragraph>
                  Resultaten {season} kommer från svenska Wikipedia:{' '}
                  {stats.sources.map((url, i) => (
                    <React.Fragment key={url}>
                      {i > 0 && (i < stats.sources.length - 1 ? ', ' : ' och ')}
                      <InlineLink href={url}>{decodeURIComponent(url.split('/').pop()!).replace(/_/g, ' ')}</InlineLink>
                    </React.Fragment>
                  ))}
                  . Tröjornas färger kommer oftast från Wikipedias artiklar om klubbarna, och annars från deras matchtröjor.
                  Texterna har licensen CC BY-SA 4.0.
                </Paragraph>
              )}
              <Paragraph>
                Tröjorna har vi ritat själva. De har lagens färger, men de är inte klubbarnas riktiga matchtröjor.
              </Paragraph>
              <Paragraph>
                Var lagen finns på kartan kommer från Wikipedia
                och <InlineLink href="https://www.geonames.org/">GeoNames</InlineLink>, med licensen CC BY 4.0.
              </Paragraph>
              <Paragraph>
                Serierna längre ner saknas än så länge. Vi lägger till dem när vi har en källa som vi får använda.
              </Paragraph>
            </View>
          </Part>
        </Columns>

        <Part>
          <View style={css('text')}>
            <SectionTitle>Saknas ditt lag, eller är något fel?</SectionTitle>
            <Paragraph>Skriv till oss, så rättar vi det.</Paragraph>
            <View style={[styles.buttons, css('actions')]}>
              <Button title="Kontakta oss" href="/kontakt" style={styles.button} testID="om-contact-btn" />
              <Button title="Se tabellen" kind="light" href="/tabell" style={styles.button} testID="om-table-btn" />
            </View>
          </View>
        </Part>
      </Later>
    </Page>
  );
}

/** How the first team in the table got its place */
function Counting({ table: { entries: [team], total, waiting } }: { table: TableAnswer }) {
  const deducted = 3 * team.wins + team.draws - team.points; // Now and then a team loses points for something it has done
  const look = { color: team.wall_text, about: team.wall_text };
  return (
    <Wall of={team} style={[styles.counting, css('counting')]}>
      <Shirt of={team.shirt} shadow isFirst label={spokenPlace(team)} style={[styles.shirt, css('counting-shirt')]} />
      <View>
        <Sum
          parts={[
            [`${team.wins} × 3`, 'vinster'], '+', [`${team.draws}`, 'oavgjorda'],
            ...(deducted ? ['−', [`${deducted}`, 'poängs avdrag'] as [string, string]] : []), '=', [`${team.points}`, 'poäng'],
          ]}
          {...look}
          style={styles.sum}
        />
        <Sum
          parts={[
            [`${team.points}`, 'poäng'], '×', [points(team.multiplier), divisionName(team.division)], '=',
            [points(team.weighted_points), 'viktade poäng'],
          ]}
          {...look}
          style={[styles.sum, styles.second, { borderTopColor: team.wall_text === colors.white ? 'rgba(255, 255, 255, 0.4)' : 'rgba(0, 0, 0, 0.3)' }]}
        />
        <Text style={[text(17, 650, team.wall_text, 1.5), styles.result, css('counting-text')]}>
          Det är mest av alla {number(total)} lag{waiting ? ' som har börjat' : ''}, så {team.short_name} har nummer 1 på ryggen.
        </Text>
      </View>
    </Wall>
  );
}

function Weights({ weights, counts }: { weights: Record<string, number>; counts: Record<string, number> }) {
  const most = Math.max(...Object.values(weights));
  return (
    <View role="table" aria-label="Seriernas vikter">
      <View role="row" style={[styles.row, styles.header]}>
        <Text role="columnheader" style={[text(14, 650, colors.muted), styles.division]}>Serie</Text>
        <Text role="columnheader" style={[text(14, 650, colors.muted), styles.number]}>Vikt</Text>
      </View>
      {Object.entries(weights).map(([division, weight]) => {
        const count = counts[division];
        return (
          <View role="row" key={division} style={styles.row}>
            <View role="rowheader" style={styles.division}>
              <Text style={text(16, count ? 700 : 400, count ? colors.ink : colors.muted, 1.25)}>{divisionName(division)}</Text>
              <Text style={text(14, 400, colors.muted, 1.2)}>{count ? `${count} lag` : 'Inte med än'}</Text>
            </View>
            <View style={styles.bars} aria-hidden>
              <View style={[styles.bar, !count && styles.later, { width: `${(100 * weight) / most}%` }]} />
            </View>
            <Text role="cell" style={[text(16, 800, count ? colors.ink : colors.muted), styles.number]}>{points(weight)}</Text>
          </View>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  counting: { marginTop: 24, paddingTop: 22, paddingHorizontal: 20, paddingBottom: 26, borderRadius: 18 },
  shirt: { width: 260, alignSelf: 'center', marginBottom: 6 },
  sum: { columnGap: 12, rowGap: 6, marginTop: 16 },
  second: { marginTop: 18, paddingTop: 18, borderTopWidth: 1 },
  result: { marginTop: 18 },
  row: { flexDirection: 'row', alignItems: 'center', minHeight: 58, borderBottomWidth: 1, borderBottomColor: colors.line },
  header: { minHeight: 36, borderBottomWidth: 2, borderBottomColor: colors.ink },
  division: { flex: 1, minWidth: 100 },
  bars: { width: '58%', paddingLeft: 14 },
  bar: { height: 22, borderRadius: 5, backgroundColor: colors.ink },
  later: { borderWidth: 2, borderColor: '#8d939b', backgroundColor: 'transparent' },
  number: { width: 52, textAlign: 'right' },
  buttons: { flexDirection: 'row', flexWrap: 'wrap', gap: 10, marginTop: 18 },
  button: { flexGrow: 1 },
});
