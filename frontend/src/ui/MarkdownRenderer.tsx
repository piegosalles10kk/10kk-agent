import React from "react";

function parseInline(text: string, key?: string | number): React.ReactNode {
  const parts: React.ReactNode[] = [];
  const regex = /(\*\*\*([^*]+)\*\*\*|\*\*([^*]+)\*\*|\*([^*\n]+)\*|`([^`\n]+)`)/g;
  let last = 0;
  let m: RegExpExecArray | null;
  let idx = 0;
  while ((m = regex.exec(text)) !== null) {
    if (m.index > last) parts.push(<span key={`t${idx++}`}>{text.slice(last, m.index)}</span>);
    if (m[1].startsWith("***"))
      parts.push(<strong key={`b${idx++}`}><em>{m[2]}</em></strong>);
    else if (m[1].startsWith("**"))
      parts.push(<strong key={`b${idx++}`} className="font-semibold text-slate-900">{m[3]}</strong>);
    else if (m[1].startsWith("*"))
      parts.push(<em key={`i${idx++}`} className="italic">{m[4]}</em>);
    else
      parts.push(<code key={`c${idx++}`} className="rounded bg-slate-100 px-1 py-0.5 text-xs font-mono text-slate-700">{m[5]}</code>);
    last = regex.lastIndex;
  }
  if (last < text.length) parts.push(<span key={`t${idx++}`}>{text.slice(last)}</span>);
  return <React.Fragment key={key}>{parts}</React.Fragment>;
}

export function MarkdownView({ content, className = "" }: { content: string; className?: string }) {
  const lines = content.split("\n");
  const nodes: React.ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const raw = lines[i];
    const line = raw.trimEnd();

    // Fenced code block
    if (line.trimStart().startsWith("```")) {
      const codeLines: string[] = [];
      i++;
      while (i < lines.length && !lines[i].trimStart().startsWith("```")) {
        codeLines.push(lines[i]);
        i++;
      }
      nodes.push(
        <pre key={i} className="my-3 overflow-x-auto rounded-lg bg-slate-800 p-4 text-xs leading-relaxed text-emerald-300">
          <code>{codeLines.join("\n")}</code>
        </pre>
      );
      i++;
      continue;
    }

    // HR
    if (/^[-*_]{3,}\s*$/.test(line)) {
      nodes.push(<hr key={i} className="my-4 border-slate-200" />);
      i++;
      continue;
    }

    // Headings
    const h1 = line.match(/^# (.+)/);
    if (h1) {
      nodes.push(<h1 key={i} className="mb-2 mt-5 text-xl font-bold text-slate-900 first:mt-0">{parseInline(h1[1])}</h1>);
      i++; continue;
    }
    const h2 = line.match(/^## (.+)/);
    if (h2) {
      nodes.push(<h2 key={i} className="mb-1.5 mt-4 border-b border-slate-200 pb-1 text-base font-semibold text-slate-800 first:mt-0">{parseInline(h2[1])}</h2>);
      i++; continue;
    }
    const h3 = line.match(/^### (.+)/);
    if (h3) {
      nodes.push(<h3 key={i} className="mb-1 mt-3 text-sm font-semibold text-slate-800">{parseInline(h3[1])}</h3>);
      i++; continue;
    }
    const h4 = line.match(/^#### (.+)/);
    if (h4) {
      nodes.push(<h4 key={i} className="mb-1 mt-2 text-xs font-semibold uppercase tracking-wide text-slate-500">{parseInline(h4[1])}</h4>);
      i++; continue;
    }

    // Unordered list — consume consecutive items
    if (/^\s*[-*+] /.test(line)) {
      const items: React.ReactNode[] = [];
      while (i < lines.length && /^\s*[-*+] /.test(lines[i])) {
        const txt = lines[i].replace(/^\s*[-*+] /, "");
        items.push(<li key={i} className="leading-relaxed">{parseInline(txt, i)}</li>);
        i++;
      }
      nodes.push(
        <ul key={`ul${i}`} className="my-2 ml-4 list-disc space-y-0.5 text-sm text-slate-700">{items}</ul>
      );
      continue;
    }

    // Ordered list
    if (/^\s*\d+\.\s/.test(line)) {
      const items: React.ReactNode[] = [];
      while (i < lines.length && /^\s*\d+\.\s/.test(lines[i])) {
        const txt = lines[i].replace(/^\s*\d+\.\s/, "");
        items.push(<li key={i} className="leading-relaxed">{parseInline(txt, i)}</li>);
        i++;
      }
      nodes.push(
        <ol key={`ol${i}`} className="my-2 ml-4 list-decimal space-y-0.5 text-sm text-slate-700">{items}</ol>
      );
      continue;
    }

    // Blockquote
    if (line.startsWith("> ")) {
      nodes.push(
        <blockquote key={i} className="my-2 border-l-4 border-slate-300 pl-3 text-sm italic text-slate-500">
          {parseInline(line.slice(2))}
        </blockquote>
      );
      i++; continue;
    }

    // Empty line
    if (line.trim() === "") {
      i++; continue;
    }

    // Paragraph
    nodes.push(
      <p key={i} className="my-1 text-sm leading-relaxed text-slate-700">{parseInline(line)}</p>
    );
    i++;
  }

  return <div className={`markdown-body ${className}`}>{nodes}</div>;
}
