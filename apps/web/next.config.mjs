/** @type {import('next').NextConfig} */
const nextConfig = {
  // NEXT_DIST_DIR lets a production build run next to `next dev` without sharing .next
  distDir: process.env.NEXT_DIST_DIR || ".next",
};

export default nextConfig;
