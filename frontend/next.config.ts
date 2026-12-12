import type { NextConfig } from "next";

const config: NextConfig = { reactStrictMode: true, poweredByHeader: false, skipTrailingSlashRedirect: true, output: "standalone",
  async headers() {
    // The worker script must never be served stale, or a fixed worker can't reach users.
    return [{ source: "/sw.js", headers: [{ key: "Cache-Control", value: "no-cache, max-age=0" }, { key: "Service-Worker-Allowed", value: "/" }] }];
  },
};
export default config;
