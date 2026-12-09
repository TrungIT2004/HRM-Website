import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  allowedDevOrigins: ['localhost', '127.0.0.1', '*'],
  typescript: { ignoreBuildErrors: true },
  async redirects() {
    return [
      { source: '/dashboard', destination: '/home', permanent: false },
      { source: '/attendance', destination: '/attendance/overview', permanent: false },
      { source: '/leave', destination: '/attendance/leave', permanent: false },
      { source: '/overtime', destination: '/attendance/overtime', permanent: false },
      { source: '/organization', destination: '/organization/overview', permanent: false },
      { source: '/management', destination: '/management/overview', permanent: false },
      { source: '/security', destination: '/security/password', permanent: false },
      { source: '/admin', destination: '/admin/onboarding', permanent: false },
      { source: '/settings', destination: '/my-profile', permanent: false },
    ];
  },
};

export default nextConfig;

