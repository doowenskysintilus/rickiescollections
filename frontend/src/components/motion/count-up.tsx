"use client";

import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { useRef } from "react";

gsap.registerPlugin(useGSAP);

/** Counts to a real figure. The server renders the final value; assistive tech reads only that. */
export function CountUp({ value }: { value: number }) {
  const shown = useRef<HTMLSpanElement>(null);
  useGSAP(
    () => {
      gsap.matchMedia().add("(prefers-reduced-motion: no-preference)", () => {
        const counter = { value: 0 };
        gsap.to(counter, {
          value,
          duration: 0.7,
          ease: "power2.out",
          onUpdate: () => {
            if (shown.current) shown.current.textContent = String(Math.round(counter.value));
          },
        });
      });
    },
    { dependencies: [value] },
  );
  return (
    <>
      <span ref={shown} aria-hidden="true">
        {value}
      </span>
      <span className="sr-only">{value}</span>
    </>
  );
}
