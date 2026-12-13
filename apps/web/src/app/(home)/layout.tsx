import type { ReactNode } from "react";

import { SearchWorkspace } from "@/components/dashboard/SearchWorkspace";

// A layout is not remounted when ?adresse= changes, so the workspace keeps its state.
export default function HomeLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <main className="main container">
      <SearchWorkspace />
      {children}
    </main>
  );
}
