// @ts-check
import { defineConfig } from "astro/config";

// A fully static build: the service worker in public/sw.js caches it for offline use.
export default defineConfig({
  output: "static",
  site: "https://example.org", // placeholder until the domain is chosen
});
