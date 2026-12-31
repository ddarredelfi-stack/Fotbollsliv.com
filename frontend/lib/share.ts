import { Platform, Share } from 'react-native';
import { SITE_URL } from './config';
import { tellGoogle } from './consent';

/** Lets the user send a text with a link to somebody. Returns what to tell the user afterwards, if there is anything to say. */
export async function share(title: string, path: string): Promise<string | undefined> {
  const isWeb = Platform.OS === 'web';
  const isCopied = isWeb && typeof navigator.share !== 'function';
  const url = (isWeb ? window.location.origin : SITE_URL) + path;
  try {
    if (isCopied) await navigator.clipboard.writeText(`${title} ${url}`);
    else await Share.share(Platform.OS === 'android' ? { message: `${title} ${url}` } : { title, url, message: title });
  } catch (error) {
    // Nothing is wrong if the user changed their mind
    return (error as Error).name === 'AbortError' ? undefined : 'Det gick inte att dela. Kopiera adressen i stället.';
  }
  const [, kind, id] = path.split(/[/?]/); // "/lag/umea-ff", or "/jamfor?lag1=umea-ff&lag2=ytterhogdals-ik"
  tellGoogle('share', { method: isCopied ? 'copy' : 'share', content_type: kind, item_id: id });
  return isCopied ? 'Texten och länken är kopierade.' : undefined;
}
