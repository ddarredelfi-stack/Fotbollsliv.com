import { Platform, Share } from 'react-native';
import { SITE_URL } from './config';

/** Lets the user send a text with a link to somebody. Returns what to tell the user afterwards, if there is anything to say. */
export async function share(title: string, path: string): Promise<string | undefined> {
  const isWeb = Platform.OS === 'web';
  const url = (isWeb ? window.location.origin : SITE_URL) + path;
  try {
    if (isWeb && typeof navigator.share !== 'function') {
      await navigator.clipboard.writeText(`${title} ${url}`);
      return 'Texten och länken är kopierade.';
    }
    await Share.share(Platform.OS === 'android' ? { message: `${title} ${url}` } : { title, url, message: title });
  } catch (error) {
    // Nothing is wrong if the user changed their mind
    if ((error as Error).name !== 'AbortError') return 'Det gick inte att dela. Kopiera adressen i stället.';
  }
}
