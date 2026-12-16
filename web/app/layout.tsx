import type { Metadata } from "next"
import "./globals.css"

export const metadata: Metadata = {
  title: "Pilot · Project workspace",
  description: "View the projects and teams you belong to.",
}

export default function Layout({ children }: Readonly<{children: React.ReactNode}>) {
  return <html lang="en"><body>{children}</body></html>
}
