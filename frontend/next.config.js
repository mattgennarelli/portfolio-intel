/** @type {import('next').NextConfig} */
module.exports = {
  reactStrictMode: true,
  transpilePackages: ["@portfolio-intel/shared-types"],
  experimental: {
    serverActions: { bodySizeLimit: "5mb" },
  },
};
