"use client";

import { Bot, Copy, FileText, ListChecks, Send, Sparkles, Trash2, Lightbulb, HelpCircle } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { useI18n } from "@/i18n/client";
import { ApiError } from "@/lib/api/client";
import {
  createAiSession, endAiSession, getAiStatus, recentHistory, sendAiMessage,
  type AiAction, type AiSession, type AiStatus, type AiTurn,
} from "@/lib/api/ai";
import type { Limits } from "@/lib/api/types";
import { formatAnswer, type Inline } from "@/lib/answer-format";

import { Button, buttonClasses } from "./Button";
import { FileDropzone } from "./FileDropzone";

interface Turn extends AiTurn { pages?: number[]; label?: string; truncated?: boolean }

function Parts({ parts }: { parts: Inline[] }) {
  return <>{parts.map((p, i) => (p.strong ? <strong key={i}>{p.text}</strong> : <span key={i}>{p.text}</span>))}</>;
}

function Answer({ text }: { text: string }) {
  return (
    <div className="flex flex-col gap-2">
      {formatAnswer(text).map((block, i) => {
        if (block.kind === "heading") return <p key={i} dir="auto" className="font-bold"><Parts parts={block.parts} /></p>;
        if (block.kind === "paragraph") return <p key={i} dir="auto"><Parts parts={block.parts} /></p>;
        const List = block.ordered ? "ol" : "ul";
        return (
          <List key={i} dir="auto" className={`flex flex-col gap-1 ps-5 ${block.ordered ? "list-decimal" : "list-disc"}`}>
            {block.items.map((item, k) => <li key={k}><Parts parts={item} /></li>)}
          </List>
        );
      })}
    </div>
  );
}

/** AI PDF Assistant: consent, upload, then questions and quick actions with page citations. */
export function AssistantPanel({ limits }: { limits: Limits }) {
  const i18n = useI18n();
  const { t } = i18n;
  const [status, setStatus] = useState<AiStatus | null | "error">(null);
  const [file, setFile] = useState<File | null>(null);
  const [consent, setConsent] = useState(false);
  const [session, setSession] = useState<AiSession | null>(null);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [question, setQuestion] = useState("");
  const [passage, setPassage] = useState("");
  const [showExplain, setShowExplain] = useState(false);
  const [answerLang, setAnswerLang] = useState<"en" | "ur">(i18n.locale);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState<number | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    getAiStatus().then(setStatus, () => setStatus("error"));
  }, []);
  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "nearest", behavior: "smooth" });
  }, [turns.length, busy]);

  const fail = (e: unknown) => setError(e instanceof ApiError ? i18n.error(e.code, e.message) : t("run.genericError"));

  async function start() {
    if (!file || !consent) return;
    setBusy(true);
    setError(null);
    try {
      setSession(await createAiSession(file, consent));
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  }

  async function run(action: AiAction, label: string, extra: { question?: string; passage?: string } = {}) {
    if (!session || busy) return;
    setBusy(true);
    setError(null);
    const history = action === "ask" ? recentHistory(turns.map(({ role, content }) => ({ role, content }))) : [];
    setTurns((all) => [...all, { role: "user", content: extra.question ?? extra.passage ?? label, label }]);
    try {
      const r = await sendAiMessage(session.session_id, { action, language: answerLang, history, ...extra });
      setTurns((all) => [...all, { role: "assistant", content: r.answer, pages: r.pages, truncated: r.truncated }]);
      if (action === "ask") setQuestion("");
      if (action === "explain") setPassage("");
    } catch (e) {
      setTurns((all) => all.slice(0, -1));
      fail(e);
    } finally {
      setBusy(false);
    }
  }

  async function end() {
    if (session) {
      try { await endAiSession(session.session_id); } catch (e) { fail(e); return; }
    }
    setSession(null);
    setTurns([]);
    setFile(null);
    setConsent(false);
  }

  if (status === null) return <p role="status" className="text-muted">{t("ai.checking")}</p>;
  if (status === "error" || !status.enabled) {
    return (
      <div role="status" className="flex gap-3 rounded-panel border border-border bg-surface-muted p-5">
        <Bot aria-hidden="true" className="size-6 shrink-0 text-muted" />
        <div>
          <p className="font-semibold">{t("ai.offTitle")}</p>
          <p className="mt-1 text-sm text-muted">{t("ai.offText")}</p>
        </div>
      </div>
    );
  }

  const providerName = status.provider === "anthropic" ? "Claude (Anthropic)" : t("ai.providerOwn");

  if (!session) {
    return (
      <div className="flex flex-col gap-4">
        {file ? (
          <div className="flex items-center gap-3 rounded-card border border-border bg-surface p-3">
            <FileText aria-hidden="true" className="size-6 shrink-0 text-primary" />
            <bdi className="min-w-0 flex-1 truncate font-medium">{file.name}</bdi>
            <button type="button" className={buttonClasses("ghost")} onClick={() => setFile(null)}>{t("ai.change")}</button>
          </div>
        ) : (
          <FileDropzone accept="application/pdf,.pdf" multiple={false}
            hint={t("ai.hint", { mb: limits.max_file_size_mb, pages: status.max_pages })}
            onFiles={(files) => setFile(files[0] ?? null)} />
        )}
        <label className="flex items-start gap-3 rounded-card border border-border bg-surface p-4">
          <input type="checkbox" className="mt-1 size-5 shrink-0 accent-[var(--fp-primary)]" checked={consent}
            onChange={(e) => setConsent(e.target.checked)} />
          <span className="text-sm">{t("ai.consent", { provider: providerName, n: limits.retention_minutes })}</span>
        </label>
        {error && <p role="alert" className="text-sm text-danger">{error}</p>}
        <Button onClick={() => void start()} disabled={!file || !consent || busy} className="w-full text-lg">
          {busy ? t("ai.reading") : t("ai.start")}
        </Button>
      </div>
    );
  }

  const quick: { action: AiAction; key: "ai.summary" | "ai.keyPoints" | "ai.quiz"; icon: typeof Sparkles }[] = [
    { action: "summary", key: "ai.summary", icon: Sparkles },
    { action: "key_points", key: "ai.keyPoints", icon: ListChecks },
    { action: "quiz", key: "ai.quiz", icon: HelpCircle },
  ];

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-3 rounded-card border border-border bg-surface p-3">
        <FileText aria-hidden="true" className="size-6 shrink-0 text-primary" />
        <span className="min-w-0 flex-1">
          <bdi className="block truncate font-semibold">{session.name}</bdi>
          <span className="block text-xs text-muted">
            {t("ai.docInfo", { pages: session.pages, words: session.words })}
            {session.mode === "retrieval" ? ` · ${t("ai.longDoc")}` : ""}
          </span>
        </span>
        <button type="button" onClick={() => void end()} className={buttonClasses("ghost")}>
          <Trash2 aria-hidden="true" className="size-5" /> {t("ai.end")}
        </button>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        {quick.map(({ action, key, icon: Icon }) => (
          <button key={action} type="button" disabled={busy} onClick={() => void run(action, t(key))}
            className="inline-flex min-h-touch items-center gap-2 rounded-full border border-border bg-surface px-4 text-sm font-medium hover:border-primary disabled:opacity-50">
            <Icon aria-hidden="true" className="size-4 text-primary" /> {t(key)}
          </button>
        ))}
        <button type="button" disabled={busy} onClick={() => setShowExplain((v) => !v)} aria-expanded={showExplain}
          className="inline-flex min-h-touch items-center gap-2 rounded-full border border-border bg-surface px-4 text-sm font-medium hover:border-primary disabled:opacity-50">
          <Lightbulb aria-hidden="true" className="size-4 text-primary" /> {t("ai.explain")}
        </button>
        <label className="ms-auto flex items-center gap-2 text-sm">
          {t("ai.answerIn")}
          <select value={answerLang} onChange={(e) => setAnswerLang(e.target.value === "ur" ? "ur" : "en")}
            className="min-h-touch rounded-card border border-border bg-surface px-2">
            <option value="en">English</option>
            <option value="ur">اردو</option>
          </select>
        </label>
      </div>

      {showExplain && (
        <form className="flex flex-col gap-2" onSubmit={(e) => { e.preventDefault(); void run("explain", t("ai.explain"), { passage }); }}>
          <label className="flex flex-col gap-1 text-sm font-semibold">
            {t("ai.passage")}
            <textarea rows={4} value={passage} maxLength={6000} onChange={(e) => setPassage(e.target.value)}
              className="rounded-card border border-border bg-surface p-3 text-base font-normal" />
          </label>
          <Button type="submit" variant="secondary" disabled={busy || !passage.trim()}>{t("ai.explainGo")}</Button>
        </form>
      )}

      <ol aria-label={t("ai.conversation")} aria-live="polite" className="flex flex-col gap-3">
        {turns.map((turn, i) => (
          <li key={i} className={turn.role === "user"
            ? "ms-8 self-end rounded-card bg-primary/10 px-4 py-2"
            : "me-2 rounded-card border border-border bg-surface p-4"}>
            {turn.role === "user" ? (
              <p dir="auto" className="whitespace-pre-wrap"><bdi>{turn.content.length > 400 ? `${turn.content.slice(0, 400)}…` : turn.content}</bdi></p>
            ) : (
              <div className="flex flex-col gap-3">
                <Answer text={turn.content} />
                {turn.truncated && <p className="text-xs text-muted">{t("ai.truncated")}</p>}
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  {turn.pages && turn.pages.length > 0 && (
                    <span className="text-muted">{t("ai.pages")}</span>
                  )}
                  {turn.pages?.map((p) => (
                    <span key={p} className="rounded-full bg-surface-muted px-2 py-1 font-semibold">{t("compare.page", { n: p })}</span>
                  ))}
                  <button type="button" className="ms-auto inline-flex min-h-touch items-center gap-1 rounded-card px-2 text-muted hover:text-text"
                    onClick={() => { void navigator.clipboard?.writeText(turn.content).then(() => setCopied(i), () => undefined); }}>
                    <Copy aria-hidden="true" className="size-4" /> {copied === i ? t("ai.copied") : t("ai.copy")}
                  </button>
                </div>
              </div>
            )}
          </li>
        ))}
        {busy && <li role="status" className="text-sm text-muted">{t("ai.thinking")}</li>}
      </ol>
      <div ref={endRef} />

      {error && <p role="alert" className="text-sm text-danger">{error}</p>}

      <form className="sticky bottom-0 -mx-4 flex gap-2 border-t border-border bg-surface/95 px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] backdrop-blur md:static md:mx-0 md:border-0 md:bg-transparent md:p-0"
        onSubmit={(e) => { e.preventDefault(); if (question.trim()) void run("ask", question, { question }); }}>
        <label htmlFor="ai-question" className="sr-only">{t("ai.ask")}</label>
        <input id="ai-question" value={question} maxLength={2000} onChange={(e) => setQuestion(e.target.value)}
          placeholder={t("ai.askPlaceholder")} disabled={busy} dir="auto"
          className="min-h-12 min-w-0 flex-1 rounded-panel border border-border bg-surface px-4 text-base" />
        <Button type="submit" disabled={busy || !question.trim()} aria-label={t("ai.send")}>
          <Send aria-hidden="true" className="size-5 rtl:-scale-x-100" />
        </Button>
      </form>
      <p className="text-xs text-muted">{t("ai.disclaimer")}</p>
    </div>
  );
}
