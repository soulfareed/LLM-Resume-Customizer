import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import { Inter, Newsreader } from "next/font/google";

import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-sans",
  display: "swap",
});

const newsreader = Newsreader({
  subsets: ["latin"],
  variable: "--font-serif",
  display: "swap",
  style: ["normal", "italic"],
});

export const metadata: Metadata = {
  title: "Tailor — AI Resume Customizer",
  description:
    "Tailor your resume to any job description with an honest, ATS-aware AI edit. No invented experience. Download as PDF, DOCX, or TXT.",
  openGraph: {
    title: "Tailor — AI Resume Customizer",
    description:
      "An honest, ATS-aware edit for every role. Upload a resume, paste a job description, download the tailored version.",
    type: "website",
  },
};

export const viewport: Viewport = {
  themeColor: "#f5f1e8",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en" className={`${inter.variable} ${newsreader.variable}`}>
      <body>{children}</body>
    </html>
  );
}
