"use client";

import { usePathname } from "next/navigation";

import { Icon } from "@/components/Icon";
import type { IconName } from "@/components/Icon";

const ITEMS: { href: string; label: string; icon: IconName; match: (path: string) => boolean }[] = [
  { href: "/", label: "Analyser une adresse", icon: "search", match: (path) => path === "/" },
  { href: "/comparer", label: "Comparer deux adresses", icon: "compare", match: (path) => path.startsWith("/comparer") },
  { href: "/#favoris", label: "Adresses enregistrées", icon: "heart", match: () => false },
];

export function AppSidebar() {
  const pathname = usePathname();

  return (
    <aside className="sidebar" aria-label="Navigation">
      <a className="sidebar-logo" href="/" aria-label="Adresia, accueil">
        <svg viewBox="0 0 32 32" width="30" height="30" aria-hidden="true">
          <path d="M4 15L16 5l12 10v12a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1z" fill="none" stroke="#1f6b49" strokeWidth="2.4" strokeLinejoin="round" />
          <path d="M11 25c0-7 4-11 11-11 0 7-4 11-11 11z" fill="#3fae6a" />
          <path d="M11 25l6-6" stroke="#fff" strokeWidth="1.6" strokeLinecap="round" />
        </svg>
      </a>
      <nav className="sidebar-nav">
        {ITEMS.map((item) => {
          const active = item.match(pathname);
          return (
            <a
              key={item.href}
              href={item.href}
              className={active ? "is-active" : undefined}
              aria-current={active ? "page" : undefined}
              title={item.label}
            >
              <Icon name={item.icon} size={20} />
              <span className="sr-only">{item.label}</span>
            </a>
          );
        })}
      </nav>
      <a
        className="sidebar-foot"
        href="https://www.data.gouv.fr"
        target="_blank"
        rel="noopener noreferrer"
        title="Sources : données publiques (data.gouv.fr)"
      >
        <Icon name="shield" size={20} />
        <span className="sr-only">Sources des données publiques</span>
      </a>
    </aside>
  );
}
