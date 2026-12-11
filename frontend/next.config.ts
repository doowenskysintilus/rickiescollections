import type { NextConfig } from "next";

const config: NextConfig = {
  // Seller links are sub-domains; this lets `next dev` serve them locally.
  allowedDevOrigins: ["*.localhost"],
  // Product photos and videos are uploaded through server actions. Both limits must allow them:
  // the proxy would otherwise silently cut the body at 10 MB.
  experimental: {
    serverActions: { bodySizeLimit: "55mb" },
    proxyClientMaxBodySize: "55mb",
  },
};

export default config;
