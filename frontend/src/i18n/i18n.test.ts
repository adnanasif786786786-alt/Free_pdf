import { describe, expect, it } from "vitest";

import { errorText, URDU_ERROR_CODES } from "./errors";
import { createI18n, interpolate } from "./index";
import { dirFor, localeFromCookie } from "./locale";
import { en, ur } from "./messages";
import { phraseUr } from "./phrases";

const URDU = /[؀-ۿ]/;

describe("catalogs", () => {
  it("Urdu has every English key, none empty, placeholders match", () => {
    for (const key of Object.keys(en) as (keyof typeof en)[]) {
      expect(ur[key], key).toBeTruthy();
      const vars = (s: string) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();
      expect(vars(ur[key]), key).toEqual(vars(en[key]));
    }
    expect(Object.keys(ur).sort()).toEqual(Object.keys(en).sort());
  });

  it("Urdu strings are written in Urdu script (except the English switch label)", () => {
    const latinOnly = Object.entries(ur).filter(([k, v]) => !URDU.test(v) && k !== "lang.switchTo");
    expect(latinOnly).toEqual([]);
  });
});

describe("helpers", () => {
  it("interpolates and leaves unknown placeholders", () => {
    expect(interpolate("{a} of {b}", { a: 1, b: 2 })).toBe("1 of 2");
    expect(interpolate("{page} stays", {})).toBe("{page} stays");
  });

  it("direction and cookie parsing", () => {
    expect(dirFor("ur")).toBe("rtl");
    expect(dirFor("en")).toBe("ltr");
    expect(localeFromCookie("ur")).toBe("ur");
    expect(localeFromCookie("fr")).toBe("en");
    expect(localeFromCookie(undefined)).toBe("en");
  });

  it("tool and category names fall back to English", () => {
    const tool = { name: "Merge PDF", description: "Join", note: "n", i18n: { ur: { name: "PDF جوڑیں", description: "جوڑیں", keywords: [], note: null } } };
    const u = createI18n("ur");
    expect(u.toolName(tool)).toBe("PDF جوڑیں");
    expect(u.toolNote(tool)).toBe("n");
    expect(u.toolName({ name: "New tool" })).toBe("New tool");
    expect(createI18n("en").toolName(tool)).toBe("Merge PDF");
    expect(u.categoryName({ slug: "edit", name: "Edit", i18n: { ur: { name: "ترمیم" } } })).toBe("ترمیم");
  });
});

describe("phrases and errors", () => {
  it("translates known phrases and patterns, keeps unknown English", () => {
    expect(phraseUr("Rotation")).toBe("گھماؤ");
    expect(phraseUr("This document has 3 pages, so page 7 doesn't exist.")).toMatch(/3.*7/);
    expect(phraseUr("Your PDF is 39% smaller.")).toBe("آپ کی PDF 39% چھوٹی ہو گئی۔");
    expect(phraseUr("Something new")).toBe("Something new");
  });

  it("errors: English unchanged, Urdu by code, phrase first", () => {
    expect(errorText("en", "wrong_password", "Wrong password.")).toBe("Wrong password.");
    expect(errorText("ur", "wrong_password", "Wrong password.")).toMatch(URDU);
    expect(errorText("ur", "unknown_code", "Plain English.")).toBe("Plain English.");
    expect(errorText("ur", "invalid_page_range", '"9-2" goes backwards. Write the smaller page first.')).toContain("9-2");
  });

  it("every backend error code has Urdu", () => {
    const backend = ["conversion_failed", "empty_file", "engine_unavailable", "field_too_long", "file_too_large", "image_too_large",
      "image_unreadable", "invalid_crop", "invalid_edit", "invalid_image", "invalid_options", "invalid_output", "invalid_page_range",
      "invalid_size", "invalid_upload", "job_busy", "job_not_found", "job_not_ready", "need_more_files", "no_files", "no_form",
      "no_output", "no_pages_left", "no_tables", "no_text", "not_encrypted", "not_found", "not_implemented", "nothing_to_do",
      "pdf_encrypted", "pdf_unreadable", "processing_failed", "processing_timeout", "protect_failed", "rate_limited",
      "redaction_incomplete", "repair_failed", "scanned_pdf", "too_large", "too_many_files", "too_many_pages", "too_many_parts",
      "tool_not_available", "tool_not_found", "unlock_failed", "unsupported_file_type", "url_not_allowed", "weak_password", "wrong_password"];
    expect(backend.filter((c) => !URDU_ERROR_CODES.includes(c))).toEqual([]);
  });
});
