import type { ReactNode } from "react";

import MarkdownDocument, { sectionHeadings } from "./MarkdownDocument";

type Props = {
  markdown: string;
  eyebrow?: string;
  rail?: ReactNode;
};

export function sopTitle(markdown: string): string {
  const heading = markdown
    .split("\n")
    .find((line) => line.startsWith("# "))
    ?.replace("# ", "")
    .trim();
  return heading || "Standard operating procedure";
}

// Three-column SOP reader: contents built from the document's own
// sections, the document, and an optional rail.
export default function SopView({ markdown, eyebrow = "Standard operating procedure", rail }: Props) {
  const headings = sectionHeadings(markdown);
  return (
    <div className="sop-layout">
      <nav className="sop-toc" aria-label="Sections">
        <h5>Contents</h5>
        <ol>
          {headings.map((heading) => (
            <li key={heading.id}>
              <a href={`#${heading.id}`}>{heading.text}</a>
            </li>
          ))}
        </ol>
      </nav>

      <article className="sop-doc">
        <header className="sop-header">
          <div className="sop-eyebrow">{eyebrow}</div>
          <h1 className="sop-title">{sopTitle(markdown)}</h1>
        </header>
        <MarkdownDocument markdown={markdown} />
      </article>

      {rail && <aside className="sop-rail">{rail}</aside>}
    </div>
  );
}
