import { ClerkProvider } from "@clerk/nextjs";
import type { Metadata } from "next";
import {
  Bricolage_Grotesque,
  Geist_Mono,
  Instrument_Sans,
} from "next/font/google";

import { Navbar } from "@/components/shell/navbar";
import { SessionSignOutSync } from "@/components/shell/session-sign-out-sync";
import { clerkAppearance } from "@/lib/clerk-appearance";
import { cn } from "@/lib/utils";

import "./globals.css";

const bricolage = Bricolage_Grotesque({
  subsets: ["latin"],
  variable: "--font-bricolage",
});

const instrumentSans = Instrument_Sans({
  subsets: ["latin"],
  variable: "--font-instrument",
});

const geistMono = Geist_Mono({
  subsets: ["latin"],
  variable: "--font-geist-mono",
});

export const metadata: Metadata = {
  title: "Inkwell",
  description: "A calm, real-time multiplayer drawing and guessing game.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={cn(
        bricolage.variable,
        instrumentSans.variable,
        geistMono.variable
      )}
    >
      <body className="flex min-h-svh flex-col bg-background">
        <ClerkProvider appearance={clerkAppearance}>
          <SessionSignOutSync />
          <Navbar />
          {children}
        </ClerkProvider>
      </body>
    </html>
  );
}
