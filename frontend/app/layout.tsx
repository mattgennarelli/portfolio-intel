import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Portfolio Intel",
  description: "Personal investment intelligence platform",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="bg-bg text-text">
      <body className="min-h-screen">{children}</body>
    </html>
  );
}
