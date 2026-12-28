import { Redirect, useLocalSearchParams, type Href } from 'expo-router';
import React from 'react';
import { Page } from '../components/Page';
import { useWhenReady } from '../lib/navigation';
import { teamPath } from '../lib/teams';

/** The teams had this address before, with the name after the "?" */
export default function OldTeamScreen() {
  const { name, season } = useLocalSearchParams<{ name?: string; season?: string }>();
  const isReady = useWhenReady(true);
  return (
    <Page title="Laget" description="Ett lag i supermaratontabellen." isHidden>
      {isReady && <Redirect href={(name ? teamPath(name, Number(season) || undefined) : '/tabell') as Href} />}
    </Page>
  );
}
