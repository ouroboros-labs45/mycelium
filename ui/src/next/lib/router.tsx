// Tiny history router. Every page and every open item has its own address; Back always works.
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode, type MouseEvent } from "react";

export const BASE = "/next";
const Ctx = createContext<{ path: string; search: string; go: (to: string, o?: { replace?: boolean }) => void }>({
  path: "/past",
  search: "",
  go: () => {},
});

const strip = (p: string) => {
  if (p === BASE || p === BASE + "/") return "/past";
  return p.startsWith(BASE + "/") ? p.slice(BASE.length) : (p === "/" ? "/past" : p);
};

export function Router({ children }: { children: ReactNode }) {
  const [loc, setLoc] = useState(() => ({ path: strip(location.pathname), search: location.search }));
  useEffect(() => {
    const on = () => setLoc({ path: strip(location.pathname), search: location.search });
    addEventListener("popstate", on);
    return () => removeEventListener("popstate", on);
  }, []);
  const go = useCallback((to: string, o: { replace?: boolean } = {}) => {
    const [rawPath, rawSearch] = to.split("?");
    const keepParams = new URLSearchParams(location.search);
    // Preserve ?sample=... across navigation, drop transient ?replay unless explicitly set
    keepParams.delete("replay");
    if (rawSearch !== undefined) {
      const nextParams = new URLSearchParams(rawSearch);
      nextParams.forEach((v, k) => keepParams.set(k, v));
    }
    const qs = keepParams.toString();
    const fullSearch = qs ? `?${qs}` : "";
    const url = BASE + rawPath + fullSearch;
    if (o.replace) history.replaceState(null, "", url);
    else history.pushState(null, "", url);
    setLoc({ path: rawPath, search: fullSearch });
  }, []);
  return <Ctx.Provider value={{ path: loc.path, search: loc.search, go }}>{children}</Ctx.Provider>;
}

export const useRoute = () => useContext(Ctx);

/** Match "/team/:id" or "/past/part/:kind" against the current path. */
export function match(pattern: string, path: string): Record<string, string> | null {
  const a = pattern.split("/").filter(Boolean);
  const b = path.split("/").filter(Boolean);
  if (a.length !== b.length) return null;
  const out: Record<string, string> = {};
  for (let i = 0; i < a.length; i++) {
    if (a[i].startsWith(":")) out[a[i].slice(1)] = decodeURIComponent(b[i]);
    else if (a[i] !== b[i]) return null;
  }
  return out;
}

export function Link({ to, children, className, replace, ...rest }: { to: string; children: ReactNode; className?: string; replace?: boolean } & Omit<React.AnchorHTMLAttributes<HTMLAnchorElement>, "href">) {
  const { go } = useRoute();
  const onClick = (e: MouseEvent<HTMLAnchorElement>) => {
    rest.onClick?.(e);
    if (e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
    e.preventDefault();
    go(to, { replace });
  };
  return <a {...rest} href={BASE + to} className={className} onClick={onClick}>{children}</a>;
}
