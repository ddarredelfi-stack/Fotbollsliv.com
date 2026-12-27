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

/** The letters in a team's badge. The data source has no short names. */
export function teamInitials(teamName: string): string {
  return teamName.substring(0, 3).toUpperCase();
}

/** "+7", "0" or "-7" */
export function signed(n: number): string {
  return n > 0 ? `+${n}` : `${n}`;
}

/** Does the name contain the text? An "ö" can be stored as one or two characters, so make them compare equal. */
export function matches(name: string, search: string): boolean {
  return name.normalize('NFC').toLowerCase().includes(search.trim().normalize('NFC').toLowerCase());
}
