import type { NextConfig } from "next";

const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=(), usb=()" },
  { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
];

const nextConfig: NextConfig = {
  // A second build (end-to-end tests, another API URL) can sit beside the main one.
  distDir: process.env.NEXT_DIST_DIR ?? ".next",
  poweredByHeader: false,
  reactStrictMode: true,
  // Keep `next dev` from writing an AGENTS.md into the repo.
  agentRules: false,
  experimental: { agentUpgrade: false },
  // Bottom left is where the demo notice sits.
  devIndicators: { position: "bottom-right" },
  turbopack: { root: __dirname },
  allowedDevOrigins: ["127.0.0.1"],
  headers: async () => [{ source: "/(.*)", headers: securityHeaders }],
};

export default nextConfig;
