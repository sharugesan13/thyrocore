import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "ThyroCore | Endocrine Clinical Informatics Platform",
  description: "Chronic thyroid management, HITL OCR ingestion, and longitudinal titration tracking",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
