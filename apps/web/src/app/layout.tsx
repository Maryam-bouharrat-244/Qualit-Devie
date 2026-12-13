import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import type { ReactNode } from "react";

import { AppSidebar } from "@/components/AppSidebar";
import { MobileTabBar, SiteFooter, SiteHeader } from "@/components/SiteChrome";

import "./theme.css";

// Self-hosted (SIL Open Font License) so builds do not depend on Google Fonts being reachable.
const jakarta = localFont({
  src: "./fonts/PlusJakartaSans-latin.woff2",
  weight: "400 800",
  variable: "--font-jakarta",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Adresia — Comprenez votre adresse",
  description: "Adresia : prix, population, environnement et services à pied pour chaque adresse en France.",
  applicationName: "Adresia",
  openGraph: {
    title: "Adresia — Comprenez votre adresse, vivez mieux",
    description: "Prix, population, environnement et services à pied pour chaque adresse en France, avec la source de chaque chiffre.",
    locale: "fr_FR",
    type: "website",
    siteName: "Adresia",
  },
};

export const viewport: Viewport = {
  themeColor: "#1f6b49",
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="fr" className={jakarta.variable}>
      <body>
        <div className="app has-sidebar">
          <AppSidebar />
          <div className="app-main">
            <SiteHeader />
            {children}
            <SiteFooter />
          </div>
          <MobileTabBar />
        </div>
      </body>
    </html>
  );
}