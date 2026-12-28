import type { Team } from './teams';

export function timeAgo(dateStr: string): string {
  const minutes = Math.floor((Date.now() - new Date(dateStr).getTime()) / 60000);
  if (Number.isNaN(minutes)) return '';
  if (minutes < 1) return 'Nyss';
  if (minutes < 60) return `${minutes} min sedan`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} tim sedan`;
  const days = Math.floor(hours / 24);
  return `${days} dag${days > 1 ? 'ar' : ''} sedan`;
}

/** "+7", "0" or "−7", with a real minus sign */
export function signed(n: number): string {
  return n > 0 ? `+${n}` : n < 0 ? `−${-n}` : '0';
}

/** Weighted points and goals: 94.4 → "94,4" and 192 → "192,0" */
export function points(n: number): string {
  return n.toFixed(1).replace('.', ',');
}

/** 1.6 → "1,6", 2 → "2" and 6553 → "6 553". A browser can do this by itself, but the first time it keeps a phone busy. */
export function number(n: number): string {
  const [whole, decimals] = `${Math.round(100 * n) / 100}`.split('.');
  return whole.replace(/\B(?=(\d{3})+$)/g, '\u00a0') + (decimals ? `,${decimals}` : '');
}

/** 33 → "33:a" (trettiotrea) and 14 → "14:e" (fjortonde). The server does the same, in sharing.py. */
export function place(rank: number): string {
  const isTeen = rank % 100 >= 10 && rank % 100 < 20;
  return `${rank}:${(rank % 10 && !isTeen) || [10, 11, 12].includes(rank) ? 'a' : 'e'}`;
}

const WORDS = ['noll', 'ett', 'två', 'tre', 'fyra', 'fem', 'sex', 'sju', 'åtta', 'nio', 'tio', 'elva', 'tolv'];

export function inWords(n: number): string {
  return WORDS[n] ?? number(n);
}

/** What people call it: nobody says "Division 1" any more */
export function divisionName(division: string): string {
  return division === 'Division 1' ? 'Ettan' : division;
}

/** "Ettan Norra" and "Division 2 Norra Svealand" */
export function seriesName({ division, league_group }: Pick<Team, 'division' | 'league_group'>): string {
  return division === 'Division 2' ? `${division} ${league_group}` : league_group;
}

/** "Upp 81 platser på ett år", or nothing if there is no last year to compare with */
export function newsOfTheYear({ rank, last_rank, is_new }: Team): string {
  if (!last_rank) return is_new ? 'Ny i tabellen' : '';
  const change = last_rank - rank;
  if (!change) return 'Samma plats som i fjol';
  const steps = Math.abs(change);
  return `${change > 0 ? 'Upp' : 'Ner'} ${steps} ${steps === 1 ? 'plats' : 'platser'} på ett år`;
}

/** Does the name contain the text? An "ö" can be stored as one or two characters, so make them compare equal. */
export function matches(name: string, search: string): boolean {
  return name.normalize('NFC').toLowerCase().includes(search.trim().normalize('NFC').toLowerCase());
}

/** Does a word in the name start like that? */
export function startsWord(name: string, search: string): boolean {
  const start = search.trim().normalize('NFC').toLowerCase();
  return name.toLowerCase().split(/[\s-]/).some((word) => word.startsWith(start));
}
