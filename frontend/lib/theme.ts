import { Platform, StyleSheet, type TextStyle, type ViewStyle } from 'react-native';

// How the site looks. Change something here and it changes on every page. The fonts are loaded in app/+html.tsx for the
// web and in components/Frame.tsx for the apps, and +html.tsx also has what depends on the width of the window.

export const colors = {
  ink: '#14181f', // Text and buttons
  muted: '#55606d',
  line: '#dfe3e8',
  surface: '#f2f4f6', // Boxes
  white: '#ffffff',
  up: '#0a7a35',
  down: '#b3261e',
  edge: '#c9d0d8', // Around white scarves, so that they are visible
};

export const FONTS = "'Familjen Grotesk', 'Familjen reserv', Arial, sans-serif";

type Weight = 400 | 500 | 600 | 700;

const texts: Record<string, TextStyle> = {};

/** The line height is a part of the size: 1.35 is for text and close to 1 for headings */
export function text(size: number, weight: Weight = 400, color = colors.ink, lineHeight = 1.35): TextStyle {
  // Made once for each look. On the web they become classes, and then the rules in app/+html.tsx can change them.
  return texts[`${size} ${weight} ${color} ${lineHeight}`] ??= StyleSheet.create({
    text: {
      fontSize: size,
      lineHeight: Math.round(size * lineHeight),
      color,
      // In the apps every weight is a font of its own
      ...(Platform.OS === 'web'
        ? { fontFamily: FONTS, fontWeight: `${weight}` }
        : { fontFamily: `FamiljenGrotesk-${weight}` }),
    },
  }).text;
}

/** Classes in app/+html.tsx, for what depends on the width of the window. The apps look like the site on a phone. */
export function css(classes: string): Pick<ViewStyle, 'display'> {
  return Platform.OS === 'web' ? { $$css: true, [classes]: classes } as object : {};
}

/** The room at the sides on a phone. What has `bleed` goes through it, all the way to the edges of the screen. */
export const PAGE_PADDING = 20;
export const bleed: ViewStyle = Platform.OS === 'web' ? css('bleed') : { marginHorizontal: -PAGE_PADDING };
