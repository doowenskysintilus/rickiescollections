"use client";

import { usePathname } from "next/navigation";
import { useEffect } from "react";

import { withoutLocale } from "@/lib/i18n/core";

/** Reports each page seen: no cookie, nothing about the person, nothing when they object. */
export function VisitBeacon() {
  const path = usePathname();
  useEffect(() => {
    const asked = navigator as Navigator & { globalPrivacyControl?: boolean };
    if (asked.globalPrivacyControl || navigator.doNotTrack === "1") return;
    if (withoutLocale(path).startsWith("/admin")) return;
    const visit = { path: window.location.pathname, referrer: document.referrer };
    navigator.sendBeacon("/mesure", JSON.stringify(visit));
  }, [path]);
  return null;
}
