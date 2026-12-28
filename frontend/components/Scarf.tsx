import React, { useId } from 'react';
import { StyleSheet, View } from 'react-native';
import { LETTERS } from '../lib/knitFont';
import { colors } from '../lib/theme';
import { Defs, G, Path, Pattern, Rect, Svg } from './Svg';

// Every team is a scarf in its own colours. A scarf is measured in stitches: a stitch is one unit in the drawing, and
// the letters are 10 stitches high. The text on it is for the eyes only, so the page has to say the same thing.

/** The colours of the scarf, the stripes and the letters. They come from the server. */
export type Wool = [string, string, string];

const LETTER_HEIGHT = 10;

// --- Knitting ---

function letter(char: string): [number, string] {
  return LETTERS[char] ?? LETTERS[char.normalize('NFD')[0]] ?? LETTERS[' '];
}

/** Every letter has the space after it in its width */
function widthOf(word: string): number {
  return [...word].reduce((width, char) => width + letter(char)[0], -1);
}

/** The outline of a word that begins at x, with y at the bottom of the letters */
function knit(word: string, x: number, y: number): string {
  let path = '';
  for (const char of word) {
    const [width, outline] = letter(char);
    path += `M${x} ${y}${outline}`;
    x += width;
  }
  return path;
}

/** White wool does not show against a white page */
const isPale = (color: string) => /^#(f.){3}$/i.test(color);
const visible = (color: string) => (isPale(color) ? colors.edge : color);

const round = (n: number) => Math.round(n * 100) / 100;

/** The threads at the end of a scarf: two in the colour of the scarf, two in that of the stripes, and so on */
function threads(count: number, spacing: number, length: number, draw: (at: number, length: number) => string) {
  const paths = ['', ''];
  for (let i = 0; i < count; i++) {
    paths[i % 4 < 2 ? 0 : 1] += draw(round((i + 0.5) * spacing), round(length - ((i * 7) % 3) * spacing * 0.35));
  }
  return paths;
}

function Threads({ paths, wool, spacing }: { paths: string[]; wool: Wool; spacing: number }) {
  return paths.map((path, i) => (
    <Path key={i} d={path} stroke={visible(wool[i])} strokeWidth={round(spacing * 0.62)} strokeLinecap="round" />
  ));
}

// Four times four stitches. Each is a "v" with one dark and one light side.
const STITCHES = Array.from({ length: 16 }, (_, i) => [i % 4, Math.floor(i / 4)]);
const DARK = STITCHES.map(([x, y]) => `M${x} ${y}l.5.46v.54l-.5-.46z`).join('');
const LIGHT = STITCHES.map(([x, y]) => `M${x + 1} ${y}l-.5.46v.54l.5-.46z`).join('');

/** The stitches, to lay over the colours */
function Cloth({ x = 0, width, height, size = 1 }: {
  x?: number; width: number | string; height: number | string; size?: number;
}) {
  const id = `cloth${useId().replace(/\W/g, '')}`;
  return (
    <>
      <Defs>
        <Pattern id={id} width={4} height={4} patternUnits="userSpaceOnUse" patternTransform={`scale(${size})`}>
          <Path d={DARK} fill="#000" opacity={0.13} />
          <Path d={LIGHT} fill="#fff" opacity={0.17} />
        </Pattern>
      </Defs>
      <Rect x={x} width={width} height={height} fill={`url(#${id})`} />
    </>
  );
}

// --- Scarves ---

const MINI_THREADS = threads(6, 2.7, 5, (y, length) => `M5 ${y}h${-length}M39 ${y}h${length}`);

/** In front of the name of a team, in tables and lists */
export function MiniScarf({ wool }: { wool: Wool }) {
  return (
    <Svg width={44} height={16} viewBox="0 0 44 16" aria-hidden style={{ flexShrink: 0 }}>
      <Threads paths={MINI_THREADS} wool={wool} spacing={2.7} />
      <Path d="M4 0h36v16H4z" fill={wool[0]} />
      <Path d="M7 0h3v16H7zM13 0h3v16h-3zM28 0h3v16h-3zM34 0h3v16h-3z" fill={wool[1]} />
      <Path d="M4.5.5h35v15h-35z" fill="none" stroke={colors.ink} strokeOpacity={0.18} />
    </Svg>
  );
}

/** From one side of the page to the other, with a place, a name and a number */
export function RowScarf({ wool, place, name, value }: { wool: Wool; place: number; name: string; value: string }) {
  const [base, stripes, letters] = wool;
  const nameAt = Math.max(25, 13 + widthOf(`${place}`));
  const left = nameAt + widthOf(name.toUpperCase()) + 4;
  const right = 6 + widthOf(value) + 29;
  return (
    <View aria-hidden style={[styles.row, { backgroundColor: base }, isPale(base) && styles.paleRow]}>
      {/* A name that is too long for the screen gets smaller letters */}
      <Svg
        width={2 * left}
        height={54}
        viewBox={`0 0 ${left} 27`}
        preserveAspectRatio="xMinYMid meet"
        style={{ flexShrink: 1, minWidth: 0 }}
      >
        <Path d={knit(`${place}`, 7, 19) + knit(name.toUpperCase(), nameAt, 19)} fill={letters} />
      </Svg>
      <Svg width={2 * right} height={54} viewBox={`0 0 ${right} 27`} style={{ flexShrink: 0 }}>
        <Path d={knit(value, 6, 19)} fill={letters} />
        <Path d={[22, 14, 6].map((x) => `M${right - x} 0h4v27h-4z`).join('')} fill={stripes} />
      </Svg>
      <Svg width="100%" height={54} style={{ position: 'absolute', left: 0, top: 0 }}>
        <Cloth width="100%" height="100%" size={2} />
      </Svg>
    </View>
  );
}

const HANGING_WIDTH = 24;
export const LONGEST = 264;

/** Hangs from the top. The length in stitches says how many points the team has. */
export function HangingScarf({ wool, place, name, length, width }: {
  wool: Wool; place: number; name: string; length: number; width?: number;
}) {
  const [base, stripes, letters] = wool;
  const middle = HANGING_WIDTH / 2, fringe = 7, body = round(Math.max(length, 90) - fringe);
  const word = name.toUpperCase(), size = round(Math.min(1, (body - 64) / widthOf(word)));
  const spacing = HANGING_WIDTH / 14, height = body + fringe;
  return (
    <Svg
      width={width ?? '100%'}
      height={width && (width / HANGING_WIDTH) * height}
      viewBox={`0 0 ${HANGING_WIDTH} ${height}`}
      aria-hidden
    >
      <Threads
        paths={threads(14, spacing, fringe, (x, long) => `M${x} ${body - 1}v${long}`)}
        wool={wool}
        spacing={spacing}
      />
      <Rect width={HANGING_WIDTH} height={body} fill={base} />
      <Path
        d={[25, ...[28, 18, 8].map((y) => round(body - y))]
          .map((y, i) => `M0 ${y}h${HANGING_WIDTH}v${i ? 5 : 3}H0z`)
          .join('')}
        fill={stripes}
      />
      <G transform={`translate(${round(middle - 0.7 * widthOf(`${place}`))} 19) scale(1.4)`}>
        <Path d={knit(`${place}`, 0, 0)} fill={letters} />
      </G>
      <G transform={`translate(${middle - (size * LETTER_HEIGHT) / 2} 33) rotate(90) scale(${size})`}>
        <Path d={knit(word, 0, 0)} fill={letters} />
      </G>
      <Cloth width={HANGING_WIDTH} height={body} />
      {isPale(base) && (
        <Path d={`M.2 0V${body}M${HANGING_WIDTH - 0.2} 0V${body}`} stroke={colors.edge} strokeWidth={0.4} />
      )}
    </Svg>
  );
}

const ARROW = 'v2h7v2l4-3-4-3v2h-7z';

/** How far a team has climbed */
export function ClimbScarf({ wool, from, to }: { wool: Wool; from: number; to: number }) {
  const [base, stripes, letters] = wool;
  const height = 19, baseline = 15, fringe = 3;
  const start = widthOf(`${from}`), end = widthOf(`${to}`), text = start + 5 + 11 + 5 + end;
  const width = Math.max(78, text + 34), x = Math.round((width - text) / 2);
  return (
    <Svg width="100%" viewBox={`0 0 ${width} ${height}`} aria-hidden>
      <Threads
        paths={threads(11, 1.8, fringe, (y, length) => `M3 ${y}h${-length}M${width - 3} ${y}h${length}`)}
        wool={wool}
        spacing={1.8}
      />
      <Rect x={2.5} width={width - 5} height={height} fill={base} />
      <Path
        d={[4, 8.4, 12.8].flatMap((at) => [at, width - at - 2.4]).map((at) => `M${round(at)} 0h2.4v19h-2.4z`).join('')}
        fill={stripes}
      />
      <Path
        d={
          knit(`${from}`, x, baseline) +
          `M${x + start + 5} ${baseline - 6}${ARROW}` +
          knit(`${to}`, x + start + 21, baseline)
        }
        fill={letters}
      />
      <Cloth x={2.5} width={width - 5} height={height} />
    </Svg>
  );
}

/** Short words share a line, as long as it does not get longer than the longest word */
function linesOf(name: string): string[] {
  const words = name.toUpperCase().match(/[^\s-]+-?/g) ?? [name];
  const longest = Math.max(...words.map(widthOf));
  const lines: string[] = [];
  for (const word of words) {
    const last = lines.at(-1);
    const together = last?.endsWith('-') ? last + word : `${last} ${word}`;
    if (last && widthOf(together) <= longest) lines[lines.length - 1] = together;
    else lines.push(word);
  }
  return lines;
}

/** At the top of the page of a team. It is 390 wide, and as wide as there is room for on the screen. */
export function TeamScarf({ wool, place, name, length }: {
  wool: Wool; place: number; name: string; length: number;
}) {
  const [base, stripes, letters] = wool;
  const lines = linesOf(name), number = 1.6 * widthOf(`${place}`);
  // The dots over a letter need room under the line above
  const steps: number[] = lines.map((line, i) => (i && /[ÅÄÖÜÉ]/.test(line) ? 15 : 13));
  const filled = steps.reduce((sum, step) => sum + step) + 16 + 18; // The name, the place and the stripes
  // As large as there is room for, both to the sides and under the buttons at the top
  const stitch = Math.min(5.5, 340 / Math.max(number, ...lines.map(widthOf)), (length - 88) / filled);
  const width = round(390 / stitch), body = round(length / stitch), fringe = 30 / stitch, spacing = 13 / stitch;
  const top = Math.max((body - filled) / 2, Math.min(0.8 * (body - filled), 100 / stitch));
  const bottoms = steps.map((_, i) => Math.round(top) - 3 + steps.slice(0, i + 1).reduce((sum, step) => sum + step));
  return (
    <Svg width="100%" viewBox={`0 0 ${width} ${round(body + fringe)}`} aria-hidden>
      <Threads
        paths={threads(30, spacing, fringe, (x, long) => `M${x} ${body - 1}v${long}`)}
        wool={wool}
        spacing={spacing}
      />
      <Rect width={width} height={body} fill={base} />
      <Path d={[18, 12, 6].map((y) => `M0 ${round(body - y)}h${width}v3H0z`).join('')} fill={stripes} />
      <Path
        d={lines.map((line, i) => knit(line, Math.round((width - widthOf(line)) / 2), bottoms[i])).join('')}
        fill={letters}
      />
      <G transform={`translate(${round((width - number) / 2)} ${bottoms[lines.length - 1] + 19}) scale(1.6)`}>
        <Path d={knit(`${place}`, 0, 0)} fill={letters} />
      </G>
      <Cloth width={width} height={body} />
      {isPale(base) && (
        <Path d={`M.1 0V${body}H${width - 0.1}V0`} fill="none" stroke={colors.edge} strokeWidth={0.2} />
      )}
    </Svg>
  );
}

const styles = StyleSheet.create({
  row: { height: 54, flexDirection: 'row', justifyContent: 'space-between', overflow: 'hidden' },
  paleRow: { borderTopWidth: 1, borderBottomWidth: 1, borderColor: colors.edge },
});
