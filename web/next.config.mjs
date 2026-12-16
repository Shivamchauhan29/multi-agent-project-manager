/** @type {import('next').NextConfig} */
const config = {
  outputFileTracingRoot: process.cwd(),
  devIndicators: false,
  poweredByHeader: false,
  experimental: { cpus: 2 },
}
export default config
