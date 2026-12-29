import { Dimensions, Platform, StyleSheet, type TextStyle, type ViewStyle } from 'react-native';

// How the site looks. Change something here and it changes on every page. Everything is black and white, and the colour
// comes from the team that somebody looks at. The fonts are loaded in lib/style.ts for the web and in components/Frame.tsx
// for the apps, and lib/style.ts also has what depends on the width of the window.

export const colors = {
  ink: '#14161a', // Text and buttons
  muted: '#555b64',
  line: '#e1e3e5',
  surface: '#eceded', // Boxes and light buttons
  onSurface: '#434850', // Muted text in a box
  onInk: '#d5d8dc', // Muted text on black
  edge: '#7b818a', // Around fields, and a switch that is off
  white: '#ffffff',
  up: '#0b6b36',
  down: '#b3261e',
};

const isWeb = Platform.OS === 'web';

export const TEXT_FONTS = "'Fotbollsliv text', 'Fotbollsliv text reserv', Arial, sans-serif";
export const HEADING_FONTS = "'Fotbollsliv heading', 'Fotbollsliv heading reserv', Arial, sans-serif";

const NUMBER_FONTS = "'Fotbollsliv numbers', Arial, sans-serif";

type Weight = 400 | 500 | 650 | 700 | 800;

/** The fonts that are not for text have only one weight each */
const OTHERS: Partial<Record<number, { web: string; app: string }>> = {
  900: { web: HEADING_FONTS, app: 'heading' },
  550: { web: NUMBER_FONTS, app: 'numbers' },
};

const texts: Record<string, TextStyle> = {};

/** Made once for each look. On the web they become classes, and then the rules in lib/style.ts can change them. There the
 * height of a line and the room between the letters also follow the size of the text. */
function look(size: number, weight: Weight | 550 | 900, color: string, lineHeight: number, spacing: number): TextStyle {
  return texts[`${size} ${weight} ${color} ${lineHeight}`] ??= StyleSheet.create({
    text: {
      fontSize: size,
      color,
      ...(isWeb
        ? {
            lineHeight: `${lineHeight}` as unknown as number,
            letterSpacing: spacing ? `${spacing}em` as unknown as number : undefined,
            fontFamily: OTHERS[weight]?.web ?? TEXT_FONTS,
            fontWeight: `${weight}`,
          }
        : {
            lineHeight: Math.round(size * lineHeight),
            letterSpacing: spacing * size,
            // In the apps every weight is a font of its own
            fontFamily: `Fotbollsliv-${OTHERS[weight]?.app ?? weight}`,
          }),
    } as TextStyle,
  }).text;
}

/** The line height is a part of the size */
export function text(size: number, weight: Weight = 400, color = colors.ink, lineHeight = 1.35): TextStyle {
  return look(size, weight, color, lineHeight, 0);
}

/** Narrow and heavy, like the letters on the back of a shirt. For headings and for large numbers. */
export function heading(size: number, color = colors.ink, lineHeight = 0.96): TextStyle {
  return look(size, 900, color, lineHeight, -0.018);
}

/** Narrow but not heavy, for a number that is worse than the one it is compared with */
export function lightNumber(size: number, color = colors.muted, lineHeight = 1): TextStyle {
  return look(size, 550, color, lineHeight, 0);
}

/** Classes in lib/style.ts, for what depends on the width of the window. The apps look like the site on a phone. */
export function css(classes: string): Pick<ViewStyle, 'display'> {
  return isWeb ? { $$css: true, [classes]: classes } as object : {};
}

const screenWidth = isWeb ? 0 : Dimensions.get('window').width;

/** A size that follows the width of a phone: `percent` of the width, but not more than `most` */
export function vw(percent: number, most: number): number {
  return isWeb ? `min(${percent}vw,${most}px)` as unknown as number : Math.min(most, Math.round((percent * screenWidth) / 100));
}

/** The room at the sides on a phone. What has `bleed` goes through it, all the way to the edges of the screen. */
export const PAGE_PADDING = 20;
export const bleed: ViewStyle = isWeb ? css('bleed') : { marginHorizontal: -PAGE_PADDING };

/** Gradients are written in the same way everywhere, but the name is not the same */
export function gradient(value: string): ViewStyle {
  return (isWeb ? { backgroundImage: value } : { experimental_backgroundImage: value }) as ViewStyle;
}

/** On every wall: a little more light at the top, and less in the corners */
export const WALL_LIGHT =
  'radial-gradient(130% 105% at 26% 8%, rgba(255, 255, 255, 0.17), rgba(255, 255, 255, 0) 46%, rgba(0, 0, 0, 0.17) 105%)';

const channels = (color: string) => [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16));

/** The same colour, as clear as `alpha` says and `darkness` darker */
export function rgba(color: string, alpha: number, darkness = 0): string {
  return `rgba(${channels(color).map((value) => Math.round(value * (1 - darkness))).join(', ')}, ${alpha})`;
}

/** The colour of a wall, for something thin on white. White walls would not be visible, so those become black. */
export function onWhite(wall: string): string {
  const [red, green, blue] = channels(wall).map((value) => (value / 255) ** 2.2);
  const light = 0.2126 * red + 0.7152 * green + 0.0722 * blue;
  return 1.05 / (light + 0.05) < 1.35 ? colors.ink : wall;
}
