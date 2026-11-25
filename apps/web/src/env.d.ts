/// <reference types="astro/client" />

interface ImportMetaEnv {
  /** The API's address, e.g. https://api.english.kalexnolasco.com. Unset: no accounts. */
  readonly PUBLIC_API_URL?: string;
}
interface ImportMeta {
  readonly env: ImportMetaEnv;
}
