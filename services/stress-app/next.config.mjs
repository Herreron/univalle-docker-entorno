/** @type {import('next').NextConfig} */
const nextConfig = {
  output: 'standalone',
  experimental: {
    // Evita que Webpack intente empaquetar bindings opcionales como pg-native
    serverComponentsExternalPackages: ['pg'],
  },
};

export default nextConfig;
