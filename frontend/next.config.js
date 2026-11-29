const path = require("path");

const backendPort = process.env.LIFEOS_BACKEND_PORT || "8000";

/** @type {import('next').NextConfig} */
const nextConfig = {
  // Stop Turbopack from walking up to C:\Users\LENOVO (a package-lock.json lives there).
  turbopack: {
    root: path.join(__dirname),
  },
  async rewrites() {
    return [
      {
        source: "/backend/:path*",
        destination: `http://127.0.0.1:${backendPort}/:path*`,
      },
    ];
  },
};

module.exports = nextConfig;
