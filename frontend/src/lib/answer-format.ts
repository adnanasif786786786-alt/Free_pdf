/** Turn an AI answer (light Markdown) into safe blocks for React — never raw HTML. */
export type Inline = { text: string; strong: boolean };
export type Block =
  | { kind: "heading"; parts: Inline[] }
  | { kind: "paragraph"; parts: Inline[] }
  | { kind: "list"; ordered: boolean; items: Inline[][] };

export function inline(text: string): Inline[] {
  const parts: Inline[] = [];
  const re = /\*\*(.+?)\*\*/g;
  let last = 0;
  for (let m = re.exec(text); m; m = re.exec(text)) {
    if (m.index > last) parts.push({ text: text.slice(last, m.index), strong: false });
    parts.push({ text: m[1]!, strong: true });
    last = m.index + m[0].length;
  }
  if (last < text.length) parts.push({ text: text.slice(last), strong: false });
  return parts.length ? parts : [{ text: "", strong: false }];
}

export function formatAnswer(answer: string): Block[] {
  const blocks: Block[] = [];
  for (const raw of answer.replace(/\r/g, "").split("\n")) {
    const line = raw.trim();
    if (!line) continue;
    const bullet = line.match(/^[-*•]\s+(.*)$/);
    const numbered = line.match(/^\d+[.)]\s+(.*)$/);
    const heading = line.match(/^#{1,4}\s+(.*)$/);
    if (bullet || numbered) {
      const ordered = Boolean(numbered);
      const item = inline((bullet ?? numbered)![1]!);
      const prev = blocks[blocks.length - 1];
      if (prev?.kind === "list" && prev.ordered === ordered) prev.items.push(item);
      else blocks.push({ kind: "list", ordered, items: [item] });
    } else if (heading) {
      blocks.push({ kind: "heading", parts: inline(heading[1]!) });
    } else {
      blocks.push({ kind: "paragraph", parts: inline(line) });
    }
  }
  return blocks;
}
