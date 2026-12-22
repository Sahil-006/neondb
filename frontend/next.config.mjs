const BACKEND_URL = process.env.BACKEND_URL || "http://127.0.0.1:8000";

/** @type {import('next').NextConfig} */
const nextConfig = {
  // Forward /api calls to FastAPI, so the browser needs no CORS setup.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${BACKEND_URL}/api/:path*` }];
  },
  experimental: { proxyTimeout: 120000 }, // the 20-lead test can be slow
};

export default nextConfig;
