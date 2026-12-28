import React from 'react';
import { StyleSheet, View } from 'react-native';
import { Page } from '../components/Page';
import { Button } from '../components/Press';
import { RowScarf } from '../components/Scarf';
import { Intro, Title } from '../components/Texts';
import { bleed, colors, css } from '../lib/theme';

export default function NotFoundScreen() {
  return (
    <Page title="Sidan är borta" description="Länken kan vara gammal eller felstavad." isHidden>
      <View style={[styles.box, css('text')]}>
        <View style={bleed}>
          <RowScarf wool={[colors.ink, colors.white, colors.white]} place={404} name="Borta" value="" />
        </View>
        <Title>Sidan är borta</Title>
        <Intro>Länken kan vara gammal eller felstavad.</Intro>
        <Button title="Till startsidan" filled href="/" style={styles.button} testID="not-found-home-btn" />
      </View>
    </Page>
  );
}

const styles = StyleSheet.create({
  box: { gap: 14 },
  button: { alignSelf: 'flex-start', marginTop: 8 },
});
