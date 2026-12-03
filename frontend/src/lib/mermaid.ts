// Lazy Mermaid loader shared by every diagram on the page. Mermaid is
// large, so it is only fetched the first time a diagram is drawn. Colours
// come from the design tokens, and Mermaid is re-initialised whenever the
// theme changes so diagrams follow light and dark mode.

let initialisedFor: string | null = null;
let counter = 0;

function token(name: string, fallback: string): string {
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return value || fallback;
}

export async function renderMermaidSvg(source: string): Promise<string> {
  const mermaid = (await import("mermaid")).default;
  const theme = document.documentElement.dataset.theme ?? "light";
  if (initialisedFor !== theme) {
    mermaid.initialize({
      startOnLoad: false,
      securityLevel: "strict",
      theme: "base",
      darkMode: theme === "dark",
      fontFamily: token("--font-sans", "sans-serif"),
      themeVariables: {
        background: token("--card", "#ffffff"),
        primaryColor: token("--card", "#ffffff"),
        primaryBorderColor: token("--line-strong", "#1d1d1f26"),
        primaryTextColor: token("--ink", "#1d1d1f"),
        secondaryColor: token("--fill", "#1d1d1f0d"),
        tertiaryColor: token("--fill", "#1d1d1f0d"),
        lineColor: token("--ink-3", "#1d1d1f66"),
        textColor: token("--ink", "#1d1d1f"),
        clusterBkg: token("--bg", "#f5f5f7"),
        clusterBorder: token("--line", "#1d1d1f14"),
        edgeLabelBackground: token("--card", "#ffffff"),
        fontSize: "14px",
      },
      flowchart: { htmlLabels: true, curve: "basis" },
    });
    initialisedFor = theme;
  }
  counter += 1;
  const id = `modus-diagram-${counter}`;
  const { svg } = await mermaid.render(id, source);
  return withThemeOverrides(svg, id);
}

// The backend's classDefs use fixed light colours so an exported diagram
// reads anywhere. In the app, step kinds follow the theme instead: the same
// shapes (dashed for exceptions, filled for policies, heavy for handoffs)
// drawn with the tokens. Same selector weight as Mermaid's own rules and
// later in the document, so these win.
function withThemeOverrides(svg: string, id: string): string {
  const css = [
    `#${id} .exception>*{fill:var(--card)!important;stroke:var(--ink-2)!important;}`,
    `#${id} .policy>*{fill:var(--fill-strong)!important;stroke:var(--line-strong)!important;}`,
    `#${id} .handoff>*{fill:var(--card)!important;stroke:var(--ink)!important;}`,
    `#${id} .missing>*{fill:var(--danger-soft)!important;stroke:var(--danger)!important;}`,
    `#${id} .exception span,#${id} .policy span,#${id} .handoff span{color:var(--ink)!important;}`,
  ].join("");
  return svg.replace("</svg>", `<style>${css}</style></svg>`);
}
