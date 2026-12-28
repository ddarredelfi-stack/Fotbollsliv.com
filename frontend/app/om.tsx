import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Icon } from '../components/Icon';
import { Later } from '../components/Later';
import { Page } from '../components/Page';
import { Button, Press } from '../components/Press';
import { Card, Intro, Paragraph, SectionTitle, Title } from '../components/Texts';
import { useApi } from '../lib/api';
import { divisionName, number } from '../lib/format';
import { useDivisions, useSeason } from '../lib/seasons';
import { colors, css, text } from '../lib/theme';

export default function AboutScreen() {
  const { season } = useSeason();
  const { multipliers, divisions } = useDivisions();
  const { data: stats } = useApi<{
    total_teams: number; division_counts: Record<string, number>; sources: string[];
  }>('/stats');

  return (
    <Page
      title="Om Fotbollsliv: så räknar vi"
      description="Så blir alla svenska herrlag jämförbara: poängen gånger seriens vikt. Här står vikterna, vilka serier som är med och varifrån resultaten kommer."
    >
      <View style={[styles.top, css('text')]}>
        <Title>Om Fotbollsliv</Title>
        <Intro>Alla svenska herrlag i en gemensam tabell, vilken serie de än spelar i.</Intro>
      </View>

      <View style={[styles.part, css('text')]}>
        <SectionTitle>Varför?</SectionTitle>
        <Paragraph>
          Alla klubbar förtjänar en plats på kartan, både storlagen i Allsvenskan och klubben där du bor. Fotboll är mer än
          toppen av pyramiden. I en gemensam tabell syns också laget som vinner nästan allt i division 2.
        </Paragraph>
      </View>

      <Later style={styles.later}>
        <View style={[styles.part, css('text')]}>
          <SectionTitle>Så räknar vi</SectionTitle>
          <Paragraph>
            Ett lag får poäng som i en vanlig serie: tre för en vinst och en för oavgjort. Sedan multiplicerar vi med seriens
            vikt, eftersom motståndet är tuffare högre upp. Skillnaderna är måttliga, så ett lag som dominerar i Ettan kan gå
            förbi ett lag i mitten av Allsvenskan.
          </Paragraph>
          <Card style={styles.formula}>
            <Text style={text(17, 600)}>Viktade poäng = (vinster × 3 + oavgjorda × 1) × seriens vikt</Text>
          </Card>
          <View role="table" aria-label="Seriernas vikter">
            <Row isHeader cells={['Nivå', 'Serie', 'Vikt', 'Vinst', 'Oavgjort']} />
            {Object.entries(multipliers).map(([division, weight], i) => (
              <Row
                key={division}
                isMuted={!!divisions.length && !divisions.includes(division)}
                cells={[`${i + 1}`, divisionName(division), number(weight), number(3 * weight), number(weight)]}
              />
            ))}
          </View>
          <Paragraph>
            En vinst i Allsvenskan ger alltså {number(3 * multipliers.Allsvenskan)} viktade poäng, och en vinst i division 3
            ger {number(3 * multipliers['Division 3'])}. Serierna i grått är inte med än.
          </Paragraph>
        </View>

        <View style={[styles.part, css('text')]}>
          <SectionTitle>Lagen {season}</SectionTitle>
          <View role="table" aria-label={`Antal lag ${season}`}>
            {stats && divisions.map((division) => (
              <Row key={division} cells={[divisionName(division), `${stats.division_counts[division]} lag`]} />
            ))}
            {stats && <Row isBold cells={['Totalt', `${number(stats.total_teams)} lag`]} />}
          </View>
          <Paragraph>
            Serierna längre ner saknas än så länge. Vi lägger till dem när vi har en källa som vi får använda.
          </Paragraph>
        </View>

        <View style={[styles.part, css('text')]}>
          <SectionTitle>Källor</SectionTitle>
          <Paragraph>
            Resultaten {season} kommer från artiklarna här under, på svenska Wikipedia. Halsdukarnas färger kommer oftast från
            klubbarnas egna artiklar där, och annars från deras matchtröjor. Texterna på Wikipedia har licensen CC BY-SA 4.0.
          </Paragraph>
          <View>
            {stats?.sources.map((url) => (
              <Press key={url} href={url} style={[styles.row, styles.line]} testID="om-source">
                <Text style={[text(16, 500), styles.first, css('hover')]}>
                  {decodeURIComponent(url.split('/').pop()!).replace(/_/g, ' ')}
                </Text>
                <Icon name="external" size={18} color={colors.muted} />
              </Press>
            ))}
          </View>
        </View>

        <Card style={css('text')}>
          <SectionTitle>Saknas ditt lag, eller är något fel?</SectionTitle>
          <Paragraph>Skriv till oss, så rättar vi det.</Paragraph>
          <View style={styles.buttons}>
            <Button title="Kontakta oss" filled href="/kontakt" testID="om-contact-btn" />
            <Button title="Se tabellen" href="/tabell" testID="om-table-btn" />
          </View>
        </Card>
      </Later>
    </Page>
  );
}

/** The second cell is the widest, or the first if there are only two */
function Row({ cells, isHeader, isBold, isMuted }: {
  cells: string[]; isHeader?: boolean; isBold?: boolean; isMuted?: boolean;
}) {
  const widest = cells.length > 2 ? 1 : 0;
  return (
    <View role="row" style={[styles.row, !isHeader && styles.line]}>
      {cells.map((cell, i) => (
        <Text
          key={i}
          role={(isHeader ? 'columnheader' : 'cell') as 'cell'}
          style={[
            text(isHeader ? 13 : 16, isBold || (i === widest && !isHeader) ? 600 : 400, isHeader || isMuted ? colors.muted : colors.ink),
            i === widest ? styles.first : i < widest ? styles.level : styles.number,
          ]}
        >
          {cell}
        </Text>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  top: { gap: 8 },
  later: { gap: 40 },
  part: { gap: 12 },
  formula: { paddingVertical: 20 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 8, minHeight: 44 },
  line: { borderTopWidth: 1, borderTopColor: colors.line },
  level: { width: 36 },
  first: { flex: 1 },
  number: { width: 64, textAlign: 'right', fontVariant: ['tabular-nums'] },
  buttons: { flexDirection: 'row', flexWrap: 'wrap', gap: 10, marginTop: 6 },
});
