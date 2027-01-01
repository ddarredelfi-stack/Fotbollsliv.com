import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { DerbyList, kilometres, NoGroup, whereItIs } from '../components/Groups';
import { Later } from '../components/Later';
import { Part } from '../components/Layout';
import { Page } from '../components/Page';
import { Press } from '../components/Press';
import { Shirt } from '../components/Shirt';
import { spokenPlace } from '../components/Teams';
import { Heading, Intro, SectionTitle, Title } from '../components/Texts';
import { Wall } from '../components/Wall';
import { useApi } from '../lib/api';
import { capital, countyName, inWords } from '../lib/format';
import type { Derby } from '../lib/teams';
import { colors, css, text } from '../lib/theme';

/** All derbies in the latest season, with the counties that have the most of them first */
export default function DerbiesScreen() {
  const { data, error } = useApi<{ season: number; derbies: Derby[] }>('/derbies');
  if (!data) return <NoGroup error={error} title="Derbyna" missing="Derbyna finns inte" about="I tabellen finns alla lagen." />;

  const { season, derbies } = data;
  const counties = [...new Set(derbies.map(({ county }) => county))]
    .map((name) => ({ name, derbies: derbies.filter(({ county }) => county === name) }))
    .sort((one, other) => other.derbies.length - one.derbies.length);
  return (
    <Page
      title={`Derbyn i svensk fotboll ${season}: ${derbies.length} möten`}
      description={`Alla ${derbies.length} derbyn från Allsvenskan till division 2, där lagen spelar i samma serie och har högst 15 km mellan sig.`}
      facts={whereItIs(['/tabell', 'Supermaratontabellen'], 'Derbyna')}
    >
      <Title>Derbyna</Title>
      <Intro>
        {capital(inWords(derbies.length))} möten mellan lag i samma serie, med högst 15 km mellan sig. De högst placerade står först.
      </Intro>
      <View style={[styles.top, css('derbies')]}>
        {derbies.slice(0, 3).map(({ slug, teams, series }) => (
          <Press key={slug} href={`/derby/${slug}`} testID="top-derby">
            <View style={styles.pair}>
              {teams.map((team) => (
                <Wall key={team.team_id} of={team} style={styles.wall}>
                  <Shirt of={team.shirt} shadow isFirst label={spokenPlace(team)} style={styles.shirt} />
                </Wall>
              ))}
            </View>
            <Heading level={2} size={28} style={[styles.name, css('hover-heading')]}>{teams[0].short_name} mot {teams[1].short_name}</Heading>
            <Text style={text(15, 400, colors.muted)}>{series}</Text>
          </Press>
        ))}
      </View>
      <Later>
        {counties.map((county) => (
          <Part key={county.name}>
            <SectionTitle about={`${capital(inWords(county.derbies.length))} ${county.derbies.length === 1 ? 'derby' : 'derbyn'}.`}>
              {countyName(county.name)}
            </SectionTitle>
            <DerbyList
              derbies={county.derbies}
              detail={(derby) => `${derby.series}, ${kilometres(derby.distance).toLowerCase()}`}
            />
          </Part>
        ))}
      </Later>
    </Page>
  );
}

const styles = StyleSheet.create({
  top: { marginTop: 24, gap: 24 },
  pair: { flexDirection: 'row', height: 230, borderRadius: 20, overflow: 'hidden' },
  wall: { flex: 1 },
  shirt: { position: 'absolute', left: '50%', top: 26, width: 168, transform: [{ translateX: '-50%' }] },
  name: { marginTop: 12, marginBottom: 4 },
});
