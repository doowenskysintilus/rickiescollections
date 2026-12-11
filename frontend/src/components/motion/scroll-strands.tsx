"use client";

import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useRef } from "react";

import { Strand, TEXTURES } from "@/components/catalog/strand";

gsap.registerPlugin(useGSAP, ScrollTrigger);

/** Three strands that slide past each other as the page scrolls. Decorative. */
export function ScrollStrands() {
  const root = useRef<HTMLDivElement>(null);

  useGSAP(
    () => {
      gsap.matchMedia().add("(prefers-reduced-motion: no-preference)", () => {
        gsap.utils.toArray<HTMLElement>("[data-strand]").forEach((strand, index) => {
          const direction = index % 2 ? 1 : -1;
          gsap.fromTo(
            strand,
            { xPercent: -14 * direction },
            {
              xPercent: 14 * direction,
              ease: "none",
              scrollTrigger: {
                trigger: root.current,
                start: "top bottom",
                end: "bottom top",
                scrub: 0.6,
              },
            },
          );
        });
      });
    },
    { scope: root },
  );

  return (
    <div ref={root} aria-hidden="true" className="space-y-2 overflow-hidden">
      {TEXTURES.map((texture) => (
        <div key={texture.value} data-strand className="-mx-[16%]">
          <Strand texture={texture.value} className="h-14 w-full text-or" />
        </div>
      ))}
    </div>
  );
}
