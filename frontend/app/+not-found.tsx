import React from 'react';
import { StyleSheet } from 'react-native';
import { Missing } from '../components/ErrorState';
import { Page } from '../components/Page';
import { TeamSearch } from '../components/Search';

export default function NotFoundScreen() {
  return (
    <Page title="Sidan är utbytt" description="Adressen är gammal eller felstavad." isFull isStill isHidden>
      <Missing title="Sidan är utbytt" about="Adressen är gammal eller felstavad. Sök efter laget i stället." shirt="gone" isPage>
        <TeamSearch style={styles.search} testID="missing-search" />
      </Missing>
    </Page>
  );
}

const styles = StyleSheet.create({
  search: { alignSelf: 'stretch', width: '100%', maxWidth: 460, marginTop: 20, marginHorizontal: 'auto' },
});
