const path = require("path");

/** @type {import('next').NextConfig} */
const nextConfig = {
  logging: {
    incomingRequests: { ignore: [/^\/backend\/api\/v1\/search(?:\/|\?|$)/] },
  },
  // Keep Turbopack inside the frontend project.
  turbopack: {
    root: path.join(__dirname),
  },
};

module.exports = nextConfig;
