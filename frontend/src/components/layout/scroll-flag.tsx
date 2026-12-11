"use client";

import { useEffect } from "react";

/** Marks the document once it has scrolled, so the menu over a header can turn solid. */
export function ScrollFlag() {
  useEffect(() => {
    const update = () => {
      document.documentElement.toggleAttribute("data-defile", window.scrollY > 24);
    };
    update();
    window.addEventListener("scroll", update, { passive: true });
    return () => window.removeEventListener("scroll", update);
  }, []);
  return null;
}
