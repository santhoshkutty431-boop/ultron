/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  distDir: process.env.ULTRON_NEXT_DIST_DIR || ".next",
  env: {
    NEXT_PUBLIC_ULTRON_LOCAL_TRUSTED_MODE: process.env.ULTRON_LOCAL_TRUSTED_MODE || (process.env.APP_ENV === "production" ? "false" : "true"),
  },
  transpilePackages: ["@creator-os/shared-types"],
  async rewrites() {
    const backendUrl = process.env.BACKEND_URL || "http://localhost:8001";
    return [
      {
        source: "/api/v1/:path*",
        destination: `${backendUrl}/api/v1/:path*`
      },
      {
        source: "/mcp/:path*",
        destination: `${backendUrl}/mcp/:path*`
      }
    ];
  }
};

module.exports = nextConfig;
