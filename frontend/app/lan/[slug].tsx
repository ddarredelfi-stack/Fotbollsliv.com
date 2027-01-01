import { useLocalSearchParams } from 'expo-router';
import React from 'react';
import { DerbyList, GroupTop, kilometres, NoGroup, Places, Ways, whereItIs, type Way } from '../../components/Groups';
import { Later } from '../../components/Later';
import { Part } from '../../components/Layout';
import { Page } from '../../components/Page';
import { PlayerList } from '../../components/Players';
import { LockerRoom } from '../../components/Teams';
import { Intro, SectionTitle, Title } from '../../components/Texts';
import { useApi } from '../../lib/api';
import { capital, countyName, divisionInText, inWords, seriesName } from '../../lib/format';
import { hasNumber, type Derby, type Player, type Team } from '../../lib/teams';

interface CountyPage {
  slug: string;
  county: string;
  season: number;
  /** How many teams that have a number, in all counties */
  total: number;
  teams: Team[];
  scorers: Player[];
  derbies: Derby[];
  others: { county: string; slug: string }[];
}

export async function generateStaticParams(): Promise<{ slug: string }[]> {
  if (process.env.EXPO_OS !== 'web') return [];
  const { default: pages } = await import('../../data/pages.json');
  return Object.keys(pages).filter((path) => path.startsWith('/counties/')).map((path) => ({ slug: path.split('/')[2] }));
}

/** "två i Allsvenskan, ett i Ettan och fem i division 2" */
function inEachDivision(teams: Team[]): string {
  const divisions = [...new Set(teams.map(({ division }) => division))].sort((one, other) => ORDER.indexOf(one) - ORDER.indexOf(other));
  const parts = divisions.map((name) => `${inWords(teams.filter(({ division }) => division === name).length)} i ${divisionInText(name)}`);
  return parts.length > 1 ? `${parts.slice(0, -1).join(', ')} och ${parts[parts.length - 1]}` : parts[0];
}

const ORDER = ['Allsvenskan', 'Superettan', 'Division 1', 'Division 2'];

export default function CountyScreen() {
  const { slug } = useLocalSearchParams<{ slug: string }>();
  const { data, error } = useApi<CountyPage>(`/counties/${encodeURIComponent(slug)}`);
  if (!data) {
    return (
      <NoGroup
        error={error}
        title="Länet"
        missing="Länet har ingen sida"
        about="Ett län får en egen sida när det har minst två lag i tabellen. I tabellen finns alla lagen."
      />
    );
  }

  const { county, season, total, teams, scorers, derbies, others } = data;
  const name = countyName(county);
  const ranked = teams.filter(hasNumber);
  const from = ranked.length > 1 ? ` från plats ${ranked[0].rank} till ${ranked[ranked.length - 1].rank}` : '';
  return (
    <Page
      title={`Fotboll i ${name}: ${teams.length} herrlag${from}`}
      description={`${ranked.length ? `${ranked[0].team_name} är bäst i ${name} ${season}. ` : ''}Se länets ${teams.length} herrlag ${season} i en och samma ordning, med derbyn och målskyttar.`}
      facts={whereItIs(['/tabell', 'Supermaratontabellen'], name)}
    >
      <GroupTop team={teams[0]} label="Bäst i länet">
        <Title>{name.replace('Västernorrland', 'Väster\u00adnorrland').replace('Götaland', 'Göta\u00adland')}</Title>
        <Intro>{capital(inWords(teams.length))} lag säsongen {season}: {inEachDivision(teams)}.</Intro>
        <Places teams={teams} total={total} />
      </GroupTop>

      <Part>
        <SectionTitle about="I den ordning som lagen har i supermaratontabellen.">Alla lag i länet</SectionTitle>
        <LockerRoom
          teams={teams}
          isWide
          detail={(team) => (team.division === 'Division 2' ? team.division : seriesName(team))}
          testID="county-team"
        />
      </Part>

      <Later>
        {!!derbies.length && (
          <Part>
            <SectionTitle about="Lag i samma serie med högst 15 km mellan sig." link={{ title: 'Alla derbyn', href: '/derbyn' }}>
              Derbyn i länet
            </SectionTitle>
            <DerbyList
              derbies={derbies.slice(0, 8)}
              detail={(derby) => `${derby.series}, ${kilometres(derby.distance).toLowerCase()}`}
            />
          </Part>
        )}
        {!!scorers.length && (
          <Part>
            <SectionTitle about="Målen gånger seriens vikt." link={{ title: 'Hela skytteligan', href: '/skytteliga' }}>
              Länets bästa målskyttar
            </SectionTitle>
            <PlayerList players={scorers} testID="county-scorer" />
          </Part>
        )}
        <Part>
          <SectionTitle>Fler län</SectionTitle>
          <Ways ways={others.map((other): Way => [`/lan/${other.slug}`, countyName(other.county)])} />
        </Part>
      </Later>
    </Page>
  );
}
