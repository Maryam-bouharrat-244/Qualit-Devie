import type { Metadata } from "next";
import type { ReactNode } from "react";

import { CompareWorkspace } from "@/components/compare/CompareWorkspace";

export const metadata: Metadata = {
  title: "Comparer deux adresses — Adresia",
  description: "Comparez côte à côte les prix, la population, les services à pied et l’environnement de deux adresses.",
};

// Hosted in the layout so ?a= / ?b= updates do not remount the comparison.
export default function CompareLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <main className="main container">
      <CompareWorkspace />
      {children}
    </main>
  );
}
