import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "KassaNazorat — Edge-AI Kassa Xavfsizligi",
  description: "O'zbekiston do'kon, minimarket va dorixonalari uchun kassa monitoringi"
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="uz">
      <body>{children}</body>
    </html>
  );
}
