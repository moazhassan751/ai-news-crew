/** @type {import('next').NextConfig} */
const nextConfig = {
  // Python routes in the /api directory are handled directly by Vercel in production.
  // In local development with `next dev`, Next.js doesn't natively run Python.
  // We specify rewrites for local dev if we were using a custom local python server, 
  // but for Vercel, it just works out of the box when deployed.
};

module.exports = nextConfig;
