import type { Start, TableAnswer, Team } from './teams';

const MONTHS = ['jan', 'feb', 'mars', 'april', 'maj', 'juni', 'juli', 'aug', 'sep', 'okt', 'nov', 'dec'];

/** "28 dec 15.50" */
export function dayAndTime(dateStr: string): string {
  const date = new Date(dateStr);
  if (Number.isNaN(date.getTime())) return '';
  const minutes = `${date.getMinutes()}`.padStart(2, '0');
  return `${date.getDate()} ${MONTHS[date.getMonth()]} ${`${date.getHours()}`.padStart(2, '0')}.${minutes}`;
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

/** 1 → "1:a", 3 → "3:e", 11 → "11:e" and 31 → "31:a". The server does the same, in sharing.py. */
export function place(rank: number): string {
  const isFirstOrSecond = [1, 2].includes(rank % 10) && ![11, 12].includes(rank % 100);
  return `${rank}:${isFirstOrSecond ? 'a' : 'e'}`;
}

/** "Etta av 148 lag" or "31:a av 148 lag" */
export function placeAmong(rank: number, total: number): string {
  return `${rank === 1 ? 'Etta' : place(rank)} av ${number(total)} lag`;
}

const WORDS = ['noll', 'ett', 'två', 'tre', 'fyra', 'fem', 'sex', 'sju', 'åtta', 'nio', 'tio', 'elva', 'tolv'];

export function inWords(n: number): string {
  return WORDS[n] ?? number(n);
}

export function capital(words: string): string {
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/** "en plats" or "sju platser" */
export function places(n: number): string {
  return n === 1 ? 'en plats' : `${inWords(n)} platser`;
}

/** What people call it: nobody says "Division 1" any more */
export function divisionName(division: string): string {
  return division === 'Division 1' ? 'Ettan' : division;
}

/** The same in the middle of a sentence: "division 2" is not a name */
export function divisionInText(division: string): string {
  return divisionName(division).replace(/^Division/, 'division');
}

/** "Ettan Norra" and "Division 2 Norra Svealand" */
export function seriesName({ division, league_group }: Pick<Team, 'division' | 'league_group'>): string {
  return division === 'Division 2' ? `${division} ${league_group}` : league_group;
}

/** "division 2 Norrland" in the middle of a sentence */
export function seriesInText(name: string): string {
  return name.replace(/^Division/, 'division');
}

// The others have a name of their own, like Skåne
const COUNTIES: Record<string, string> = {
  Jönköping: 'Jönköpings län', Kalmar: 'Kalmar län', Stockholm: 'Stockholms län', Uppsala: 'Uppsala län', Örebro: 'Örebro län',
};

export function countyName(county: string): string {
  return COUNTIES[county] ?? county;
}

/** "Upp 20 platser på en vecka", or "Upp 81 platser sedan 2025" when the season is over. Nothing if there is no place to
 * compare with. "season" is the year that it is about. */
export function newsOf({ rank, last_rank, since, is_new }: Team, season: number): string {
  if (!rank || !last_rank) return is_new ? `Ny i tabellen ${season}` : '';
  const change = last_rank - rank;
  if (!change) return `Samma plats som ${since === 'week' ? 'för en vecka sedan' : season - 1}`;
  const steps = Math.abs(change);
  return `${change > 0 ? 'Upp' : 'Ner'} ${steps === 1 ? 'en plats' : `${steps} platser`} ${since === 'week' ? 'på en vecka' : `sedan ${season - 1}`}`;
}

/** What the arrows are about, when there are any */
export function aboutTheArrow({ is_over: isOver, season }: Pick<TableAnswer, 'is_over' | 'season'>): string {
  return isOver ? `Pilen jämför med ${season - 1}.` : 'Pilen visar förändringen på en vecka.';
}

/** "Slutade etta 2026" or "Slutade 132:a 2026", or nothing if it was not in the table */
export function lastYear({ last_year }: Team, season: number): string {
  return last_year ? `Slutade ${last_year === 1 ? 'etta' : place(last_year)} ${season - 1}` : '';
}

/** "3–4 april", or nothing if we do not know when it begins, or if those days have been. "today" is from useToday. */
export function daysOf(start: Start | null, today?: string): string | null {
  return start?.until && !(today && today > start.until) ? start.days : null;
}

/** "Division 2 börjar 17–18 april. Numret kommer när laget har spelat sin första match." */
export function whatTheyWaitFor(start: Start | null, today?: string): string {
  const days = daysOf(start, today);
  const begins = days && start?.series ? `${capital(start.series)} börjar ${days}. ` : '';
  return `${begins}Numret kommer när laget har spelat sin första match.`;
}

/** Easy to compare: small letters and no dots, so that "Orebro" finds Örebro */
export function plain(text: string): string {
  return text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
}
