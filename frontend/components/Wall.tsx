import React from 'react';
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import type { TeamShirt } from '../lib/teams';
import { colors, css, gradient, rgba, WALL_LIGHT } from '../lib/theme';
import { Press } from './Press';

export type WallColors = Pick<TeamShirt, 'wall' | 'wall_text'>;

/** For what does not have a team */
export const GREY_WALL: WallColors = { wall: '#dfe1e3', wall_text: '#111111' };
export const DARK_WALL: WallColors = { wall: '#24272d', wall_text: colors.white };

interface Props {
  of: WallColors;
  children: React.ReactNode;
  style?: StyleProp<ViewStyle>;
  /** The page begins here, so on a phone the header of the site is on this wall, or a half of it */
  isTop?: boolean | 'left' | 'right';
  href?: string;
  'aria-label'?: string;
  testID?: string;
}

/** Classes for what is in front of a wall. The logo and the way to the account become white too, if they are there. */
export function onWall(of: WallColors, isTop: Props['isTop'] = false): string {
  if (of.wall_text !== colors.white) return '';
  return ` on-dark${isTop && isTop !== 'right' ? ' white-logo' : ''}${isTop && isTop !== 'left' ? ' white-account' : ''}`;
}

/** What a shirt hangs on. The colour comes from the team. */
export function Wall({ of, children, style, isTop, ...props }: Props) {
  const look = [styles.wall, { backgroundColor: of.wall }, css(`wall${onWall(of, isTop)}`), style];
  return props.href ? <Press style={look} {...props}>{children}</Press> : <View style={look} {...props}>{children}</View>;
}

/** Text at the bottom of a wall. Behind it the shirt fades away. */
export function WallText({ of, children, style }: { of: WallColors; children: React.ReactNode; style?: StyleProp<ViewStyle> }) {
  return (
    <View style={[styles.text, css('wall-text'), style]}>
      <View
        style={[styles.fade, css('fade'), gradient(`linear-gradient(${rgba(of.wall, 0, 0.09)}, ${rgba(of.wall, 1, 0.09)} 58%)`)]}
      />
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  wall: { overflow: 'hidden', ...gradient(WALL_LIGHT) },
  text: { position: 'absolute', left: 20, right: 20, bottom: 20 },
  fade: { position: 'absolute', left: -20, right: -20, top: -90, bottom: -20 },
});
