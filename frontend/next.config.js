const path = require("path");

/** @type {import('next').NextConfig} */
const nextConfig = {
  // Keep Turbopack inside the frontend project.
  turbopack: {
    root: path.join(__dirname),
  },
};

module.exports = nextConfig;
