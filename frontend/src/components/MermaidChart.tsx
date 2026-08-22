"use client";

import React, { useEffect, useRef } from "react";
import mermaid from "mermaid";

mermaid.initialize({
  startOnLoad: false,
  theme: "default",
  securityLevel: "loose",
});

export default function MermaidChart({ chart }: { chart: string }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (ref.current && chart) {
      const id = `mermaid-${Math.random().toString(36).substring(2)}`;
      
      mermaid.render(id, chart).then((result) => {
        if (ref.current) {
          ref.current.innerHTML = result.svg;
          
          // FIX: Stop Mermaid from shrinking the graph to a microscopic size!
          // This forces the SVG to render at its natural readable size.
          const svgElement = ref.current.querySelector("svg");
          if (svgElement) {
            svgElement.style.maxWidth = "none";
            svgElement.style.height = "auto";
          }
        }
      }).catch(err => console.error("Mermaid parsing error:", err));
    }
  }, [chart]);

  // Use 'min-w-max' so the container stretches with the massive graph and allows smooth scrolling
  // Wraps the diagram in a scrollable canvas that won't break your page width
  return (
    <div className="w-full max-w-full overflow-auto bg-white p-4 cursor-move">
      <div ref={ref} className="min-w-max flex justify-center items-center" />
    </div>
  );
}
