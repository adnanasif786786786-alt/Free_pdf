"use client";

import { CircleAlert, Cpu, SlidersHorizontal } from "lucide-react";
import { useCallback, useEffect, useMemo, useReducer, useRef, useState } from "react";

import { ApiError } from "@/lib/api/client";
import { chooseEngine, currentDevice, hasImageMetadata } from "@/lib/client/engine";
import { ClientToolError } from "@/lib/client/pdf-ops";
import { runBatchInBrowser, runInBrowser } from "@/lib/client/run-local";
import { addHistory } from "@/lib/history/store";
import { recordToolUse } from "@/lib/history/recent-tools";
import { uploadJob, waitForJob } from "@/lib/api/jobs";
import type { Limits, Tool } from "@/lib/api/types";
import { acceptAttribute, checkNewFiles, moveItem, type FileProblem } from "@/lib/files";
import { defaultValues, fieldsFromSchema, isVisible, localizeFields, visibleValues, type FieldSpec } from "@/lib/options-schema";
import { initialRunnerState, runnerReducer } from "@/lib/runner-state";
import { useMedia } from "@/lib/use-media";
import { acceptedLabel } from "@/lib/tool-content";

import { BottomSheet } from "./BottomSheet";
import { Button } from "./Button";
import { FileDropzone } from "./FileDropzone";
import { FileList, type PickedFile } from "./FileList";
import { OptionsForm, type OptionValues } from "./OptionsForm";
import { ProgressBar } from "./ProgressBar";
import { ResultPanel } from "./ResultPanel";
import { StepIndicator, stepFor } from "./StepIndicator";
import { useI18n } from "@/i18n/client";

/** Widgets that need the full page width stay inline instead of in the mobile sheet. */
const LARGE_WIDGETS = new Set<FieldSpec["kind"]>(["pages", "page-order", "cropper", "pdf-cropper", "pdf-editor", "redact-areas", "form-fields", "form-builder"]);

let nextId = 0;

export function ToolRunner({ tool, limits }: { tool: Tool; limits: Limits }) {
  const i18n = useI18n();
  const { t } = i18n;
  const toolName = i18n.toolName(tool);
  const fields = useMemo(() => localizeFields(fieldsFromSchema(tool.options_schema), i18n.phrase), [tool.options_schema, i18n]);
  const [files, setFiles] = useState<PickedFile[]>([]);
  const [problems, setProblems] = useState<FileProblem[]>([]);
  const [values, setValues] = useState<OptionValues>(() => defaultValues(fields));
  const [state, dispatch] = useReducer(runnerReducer, initialRunnerState);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [downloaded, setDownloaded] = useState(false);
  const desktop = useMedia("(min-width: 768px)");
  const abortRef = useRef<AbortController | null>(null);
  const recordedRef = useRef<string | null>(null);

  // Remember finished work on this device (Recent files, recently used tools).
  useEffect(() => {
    if (state.stage !== "done") return;
    const key = state.job?.job_id ?? state.local?.url ?? null;
    if (!key || recordedRef.current === key) return;
    recordedRef.current = key;
    recordToolUse(tool.slug);
    const inputs = files.map((p) => ({ name: p.file.name, size: p.file.size }));
    if (state.job) {
      const expires = state.job.expires_at ? Date.parse(state.job.expires_at) : Date.now() + limits.retention_minutes * 60_000;
      addHistory({
        id: state.job.job_id, tool: tool.slug, toolName: tool.name, jobId: state.job.job_id, inputs,
        outputs: state.job.outputs.map((o) => ({ name: o.name, size: o.size })),
        createdAt: Date.now(), expiresAt: Number.isFinite(expires) ? expires : null,
      });
    } else if (state.local) {
      const outputs = state.local.items
        ? state.local.items.map((i) => ({ name: i.name, size: i.size }))
        : [{ name: state.local.name, size: state.local.size }];
      addHistory({
        id: `local-${Date.now().toString(36)}`, tool: tool.slug, toolName: tool.name, jobId: null, inputs, outputs,
        createdAt: Date.now(), expiresAt: null,
      });
    }
  }, [state.stage, state.job, state.local, files, tool, limits.retention_minutes]);

  // Page-based settings belong to one document: reset them when it changes.
  const firstFileId = files[0]?.id;
  useEffect(() => {
    setValues(defaultValues(fields));
  }, [firstFileId, fields]);

  const busy = state.stage === "uploading" || state.stage === "processing" || state.stage === "local";
  const multiple = tool.max_files > 1;
  const hint = `${t("drop.hint", { types: acceptedLabel(tool, i18n), mb: limits.max_file_size_mb })}${
    multiple ? t("drop.hintEach", { n: tool.max_files }) : ""
  }${tool.batch ? t("drop.hintBatch") : ""}`;

  const addFiles = useCallback(
    (incoming: File[]) => {
      setFiles((current) => {
        const { accepted, problems: found } = checkNewFiles(
          tool,
          limits,
          current.map((p) => p.file),
          incoming,
          i18n,
        );
        setProblems(found);
        return [...current, ...accepted.map((file) => ({ id: `f${nextId++}`, file }))];
      });
    },
    [tool, limits, i18n],
  );

  async function run() {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const options = visibleValues(fields, values);
    const picked = files.map((p) => p.file);

    // Light tools run on the device when it can handle them; anything that
    // goes wrong there (other than a problem with the input) falls back to the server.
    const imageHeads = picked.some((f) => f.type.startsWith("image/"))
      ? await Promise.all(picked.map(async (f) => new Uint8Array(await f.slice(0, 128 * 1024).arrayBuffer())))
      : [];
    const engine = chooseEngine(tool, picked, currentDevice(), {
      options,
      imagesHaveMetadata: imageHeads.some(hasImageMetadata),
    });
    if (engine === "browser") {
      dispatch({ type: "local-start" });
      try {
        const result = tool.batch && picked.length > 1
          ? await runBatchInBrowser(tool.slug, picked, options)
          : await runInBrowser(tool.slug, picked, options);
        dispatch({ type: "local-done", result });
        return;
      } catch (error) {
        if (error instanceof ClientToolError) {
          dispatch({ type: "fail", message: i18n.phrase(error.message) });
          return;
        }
        // Fall through to the server.
      }
    }

    dispatch({ type: "start" });
    try {
      const job = await uploadJob({
        tool: tool.slug,
        files: picked,
        options,
        signal: controller.signal,
        onProgress: (fraction) => dispatch({ type: "upload-progress", fraction }),
      });
      dispatch({ type: "uploaded", job });
      if (job.status !== "done" && job.status !== "failed") {
        await waitForJob(job.job_id, (update) => dispatch({ type: "job-update", job: update }), {
          signal: controller.signal,
        });
      }
    } catch (error) {
      if (error instanceof ApiError && error.code === "aborted") return;
      dispatch({
        type: "fail",
        message: error instanceof ApiError ? i18n.error(error.code, error.message) : t("run.genericError"),
      });
    }
  }

  function reset() {
    abortRef.current?.abort();
    setFiles([]);
    setProblems([]);
    setValues(defaultValues(fields));
    setDownloaded(false);
    dispatch({ type: "reset" });
  }

  const step = <StepIndicator current={stepFor(state.stage, files.length > 0, downloaded)} />;
  if (state.stage === "done" && (state.job || state.local)) {
    return (
      <div className="flex flex-col gap-4">
        {step}
        <ResultPanel job={state.job} local={state.local} inputs={files.map((p) => p.file)} onReset={reset} onDownload={() => setDownloaded(true)} />
      </div>
    );
  }

  const shown = fields.filter((f) => isVisible(f, values));
  const inlineFields = fields.filter((f) => LARGE_WIDGETS.has(f.kind));
  const sheetFields = fields.filter((f) => !LARGE_WIDGETS.has(f.kind));
  const sheetSummary = shown
    .filter((f) => !LARGE_WIDGETS.has(f.kind) && f.kind !== "password" && f.kind !== "image-data")
    .slice(0, 3)
    .map((f) => {
      const v = values[f.name];
      const label = f.kind === "choice" ? f.choices.find((c) => c.value === v)?.label : typeof v === "boolean" ? (v ? t("run.on") : t("run.off")) : String(v ?? "");
      return `${f.label}: ${label}`;
    })
    .join(" · ");
  const optionsForm = (subset: FieldSpec[]) => (
    <OptionsForm
      fields={subset}
      values={values}
      file={files[0]?.file ?? null}
      disabled={busy}
      onChange={(name, value) => setValues((current) => ({ ...current, [name]: value }))}
    />
  );

  return (
    <div className="flex flex-col gap-6">
      {step}
      {files.length === 0 ? (
        <FileDropzone accept={acceptAttribute(tool)} multiple={multiple} hint={hint} onFiles={addFiles} />
      ) : (
        <>
          <FileList
            files={files}
            reorderable={multiple && !tool.batch}
            disabled={busy}
            onRemove={(id) => setFiles((current) => current.filter((p) => p.id !== id))}
            onMove={(from, to) => setFiles((current) => moveItem(current, from, to))}
          />
          {multiple && files.length < tool.max_files && !busy && (
            <FileDropzone accept={acceptAttribute(tool)} multiple hint={hint} compact onFiles={addFiles} />
          )}
        </>
      )}

      {problems.length > 0 && (
        <ul role="alert" className="flex flex-col gap-1 rounded-card border border-danger bg-surface p-3 text-sm">
          {problems.map((problem, index) => (
            <li key={`${problem.name}-${index}`} className="flex gap-2">
              <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-danger" />
              <span>
                <strong className="font-semibold">{problem.name}:</strong> {problem.message}
              </span>
            </li>
          ))}
        </ul>
      )}

      {(files.length > 0 || tool.min_files === 0) && fields.length > 0 && (
        <>
          {/* Desktop: settings inline. Mobile: simple settings in a bottom sheet. */}
          {desktop ? (
          <section aria-labelledby="options-title" className="rounded-panel border border-border bg-surface p-4">
            <h2 id="options-title" className="mb-4 text-lg font-bold">{t("run.settings")}</h2>
            {optionsForm(fields)}
          </section>
          ) : (
          <div className="flex flex-col gap-4">
            {sheetFields.some((f) => isVisible(f, values)) && (
              <button type="button" onClick={() => setSheetOpen(true)} disabled={busy}
                className="flex min-h-touch items-center gap-3 rounded-panel border border-border bg-surface p-4 text-start">
                <SlidersHorizontal aria-hidden="true" className="size-5 shrink-0 text-primary" />
                <span className="min-w-0">
                  <span className="block font-semibold">{t("run.settings")}</span>
                  <span className="block truncate text-sm text-muted">{sheetSummary || t("run.tapToChange")}</span>
                </span>
              </button>
            )}
            {inlineFields.some((f) => isVisible(f, values)) && (
              <section aria-label={t("run.pages")} className="rounded-panel border border-border bg-surface p-4">{optionsForm(inlineFields)}</section>
            )}
            <BottomSheet open={sheetOpen} title={t("run.settings")} onClose={() => setSheetOpen(false)}>
              {optionsForm(sheetFields)}
              <Button className="mt-6 w-full" onClick={() => setSheetOpen(false)}>{t("run.done")}</Button>
            </BottomSheet>
          </div>
          )}
        </>
      )}

      {state.stage === "local" && (
        <p role="status" className="flex items-center gap-2 rounded-card bg-surface-muted p-3 text-sm font-medium">
          <Cpu aria-hidden="true" className="size-4 text-primary" />
          {t("run.onDevice")}
        </p>
      )}
      {state.stage === "uploading" && <ProgressBar label={t("run.uploading")} value={state.uploadFraction} />}
      {state.stage === "processing" && (
        <ProgressBar label={i18n.locale === "en" && state.job?.message ? state.job.message : t("run.processing")} value={(state.job?.progress ?? 0) / 100} />
      )}

      {state.stage === "error" && state.error && (
        <div role="alert" className="flex gap-3 rounded-card border border-danger bg-surface p-4">
          <CircleAlert aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-danger" />
          <p>
            {state.job?.status === "failed" && state.job.error
              ? i18n.error(state.job.error.code, state.job.error.message)
              : state.error}
          </p>
        </div>
      )}

      {(files.length > 0 || tool.min_files === 0) && (
        // Sticky at the bottom of the screen on phones, normal button on larger screens.
        <div className="sticky bottom-0 z-30 -mx-4 border-t border-border bg-surface/95 px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] backdrop-blur md:static md:mx-0 md:border-0 md:bg-transparent md:p-0">
          <Button onClick={run} disabled={busy} className="w-full text-lg">
            {state.stage === "error" ? t("run.tryAgain") : busy ? t("run.working") : toolName}
          </Button>
        </div>
      )}
    </div>
  );
}
