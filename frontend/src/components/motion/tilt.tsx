"use client";

import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { useRef } from "react";

gsap.registerPlugin(useGSAP);

/** Leans its content slightly toward the mouse. Mouse only, never on touch. */
export function Tilt({ children, className }: { children: React.ReactNode; className?: string }) {
  const root = useRef<HTMLDivElement>(null);

  useGSAP(
    () => {
      gsap
        .matchMedia()
        .add("(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)", () => {
          const node = root.current!;
          const card = node.firstElementChild as HTMLElement;
          gsap.set(card, { transformPerspective: 900 });
          const options = { duration: 0.4, ease: "power3.out" };
          const rotateX = gsap.quickTo(card, "rotationX", options);
          const rotateY = gsap.quickTo(card, "rotationY", options);
          const lift = gsap.quickTo(card, "y", options);
          const move = (event: PointerEvent) => {
            const box = node.getBoundingClientRect();
            rotateY(((event.clientX - box.left) / box.width - 0.5) * 7);
            rotateX((0.5 - (event.clientY - box.top) / box.height) * 7);
            lift(-8);
          };
          const rest = () => {
            rotateX(0);
            rotateY(0);
            lift(0);
          };
          node.addEventListener("pointermove", move);
          node.addEventListener("pointerleave", rest);
          return () => {
            node.removeEventListener("pointermove", move);
            node.removeEventListener("pointerleave", rest);
          };
        });
    },
    { scope: root },
  );

  return (
    <div ref={root} className={className}>
      {children}
    </div>
  );
}
