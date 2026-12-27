import { router } from 'expo-router';

/** Go back, or to the home page if the screen was opened directly from a link and there is nothing to go back to */
export function goBack() {
  if (router.canGoBack()) {
    router.back();
  } else {
    router.replace('/');
  }
}
