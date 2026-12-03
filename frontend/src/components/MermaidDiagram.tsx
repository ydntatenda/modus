import { useEffect, useRef, useState } from "react";

import { renderMermaidSvg } from "../lib/mermaid";

type Props = {
  source: string;
  label: string;
};

// Renders a Mermaid source string. Loading and error states live here so
// every diagram on the page behaves the same way.
export default function MermaidDiagram({ source, label }: Props) {
  const container = useRef<HTMLDivElement | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");
  const [error, setError] = useState<string | null>(null);
  const [themeTick, setThemeTick] = useState(0);

  useEffect(() => {
    const bump = () => setThemeTick((n) => n + 1);
    window.addEventListener("modus-theme", bump);
    return () => window.removeEventListener("modus-theme", bump);
  }, []);

  useEffect(() => {
    let alive = true;
    setState("loading");
    setError(null);
    renderMermaidSvg(source)
      .then((svg) => {
        if (!alive) return;
        if (container.current) container.current.innerHTML = svg;
        setState("ready");
      })
      .catch((err) => {
        if (!alive) return;
        setError(err instanceof Error ? err.message : "Diagram render failed.");
        setState("error");
      });
    return () => {
      alive = false;
    };
  }, [source, themeTick]);

  return (
    <figure className="diagram-svg-frame" aria-label={label} aria-busy={state === "loading"}>
      {state === "loading" && <div className="state-line">Drawing the diagram.</div>}
      {state === "error" && (
        <div className="notice notice-error" role="alert">
          The diagram could not be drawn: {error}
        </div>
      )}
      <div ref={container} className="diagram-svg" />
      <figcaption className="diagram-legend">
        <span className="legend-item legend-procedure">Procedure</span>
        <span className="legend-item legend-exception">Exception</span>
        <span className="legend-item legend-policy">Policy</span>
        <span className="legend-item legend-handoff">Handoff</span>
        <span className="legend-item legend-implicit">Dashed: implied next step</span>
      </figcaption>
    </figure>
  );
}
