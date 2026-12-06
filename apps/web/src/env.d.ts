/// <reference types="astro/client" />

interface ImportMetaEnv {
  /** The API's address, e.g. https://api.english.kalexnolasco.com. Unset: no accounts. */
  readonly PUBLIC_API_URL?: string;
  /** Only for the Android app: the course snapshot inside the app (e.g. /curso). Unset: the course comes from the API. */
  readonly PUBLIC_COURSE_URL?: string;
  /** Set to 1 in the Android app build: no service worker (the files are already on the phone). */
  readonly PUBLIC_APP?: string;
}
interface ImportMeta {
  readonly env: ImportMetaEnv;
}
