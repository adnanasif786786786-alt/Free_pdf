/**
 * Urdu messages for the API's error codes. The server always sends an
 * English message too; it's used when a code isn't listed here.
 */
import { phraseUr } from "./phrases";
import type { Locale } from "./locale";

const UR_BY_CODE: Record<string, string> = {
  conversion_failed: "فائل تبدیل نہیں ہو سکی۔ کوئی اور فائل آزمائیں یا دوبارہ کوشش کریں۔",
  empty_file: "یہ فائل خالی ہے۔",
  engine_unavailable: "یہ ٹول ابھی سرور پر دستیاب نہیں۔ بعد میں کوشش کریں۔",
  field_too_long: "ایک خانے میں متن بہت لمبا ہے۔ اسے چھوٹا کریں۔",
  file_too_large: "فائل بہت بڑی ہے۔ چھوٹی فائل آزمائیں۔",
  image_too_large: "تصویر بہت بڑی ہے۔ چھوٹی تصویر آزمائیں۔",
  image_unreadable: "یہ تصویر پڑھی نہیں جا سکی۔ ہو سکتا ہے فائل خراب ہو۔",
  invalid_crop: "تراشنے کا حصہ درست نہیں۔ اسے دوبارہ بنائیں۔",
  invalid_edit: "ایک ترمیم درست نہیں۔ اسے ہٹا کر دوبارہ کوشش کریں۔",
  invalid_image: "یہ درست تصویر نہیں۔ PNG یا JPG چنیں۔",
  invalid_options: "ایک سیٹنگ درست نہیں۔ سیٹنگز دیکھ کر دوبارہ کوشش کریں۔",
  invalid_output: "نتیجہ جانچ میں درست نہیں نکلا، اس لیے ہم نے اسے نہیں دیا۔ دوبارہ کوشش کریں۔",
  invalid_page_range: "صفحات کی حد درست نہیں۔ ایسے لکھیں: 1-3, 5",
  invalid_size: "سائز درست نہیں۔",
  invalid_upload: "اپ لوڈ درست نہیں تھا۔ دوبارہ کوشش کریں۔",
  job_busy: "یہ فائل ابھی پراسیس ہو رہی ہے۔ مکمل ہونے کا انتظار کریں، پھر حذف کریں۔",
  job_not_found: "یہ فائل اب موجود نہیں۔ فائلیں خود بخود حذف ہو جاتی ہیں۔",
  job_not_ready: "آپ کی فائل ابھی تیار نہیں۔ پراسیس مکمل ہونے دیں۔",
  need_more_files: "اس ٹول کے لیے مزید فائلیں شامل کریں۔",
  no_files: "پہلے فائل شامل کریں۔",
  no_form: "اس PDF میں کوئی فارم نہیں۔",
  no_output: "پراسیس سے کوئی فائل نہیں بنی۔",
  no_pages_left: "تمام صفحات نہیں ہٹائے جا سکتے۔ کم از کم ایک رکھیں۔",
  no_tables: "اس PDF میں کوئی جدول نہیں ملا۔",
  no_text: "اس PDF میں متن نہیں ملا۔ اگر یہ اسکین ہے تو پہلے OCR PDF آزمائیں۔",
  not_encrypted: "اس PDF پر پاس ورڈ نہیں ہے۔",
  not_found: "نہیں ملا۔",
  not_implemented: "یہ ٹول ابھی دستیاب نہیں۔",
  nothing_to_do: "کرنے کو کچھ نہیں۔ سیٹنگز بدلیں۔",
  pdf_encrypted: "یہ PDF پاس ورڈ سے محفوظ ہے۔ پہلے Unlock PDF سے اسے کھولیں۔",
  pdf_unreadable: "یہ PDF پڑھی نہیں جا سکی۔ ہو سکتا ہے یہ خراب ہو؛ پہلے PDF مرمت کریں آزمائیں۔",
  processing_failed: "پراسیس ناکام ہو گیا۔ دوبارہ کوشش کریں۔",
  processing_timeout: "اس میں بہت وقت لگ گیا۔ چھوٹی فائل آزمائیں۔",
  protect_failed: "PDF پر پاس ورڈ نہیں لگ سکا۔",
  rate_limited: "بہت زیادہ درخواستیں۔ ایک منٹ رک کر دوبارہ کوشش کریں۔",
  redaction_incomplete: "سب کچھ نہیں مٹایا جا سکا، اس لیے ہم نے فائل نہیں دی۔",
  repair_failed: "یہ PDF مرمت نہیں ہو سکی۔",
  scanned_pdf: "یہ PDF اسکین لگتی ہے۔ پہلے OCR آن کریں۔",
  too_large: "فائلیں بہت بڑی ہیں۔",
  too_many_files: "بہت زیادہ فائلیں۔ کچھ ہٹائیں۔",
  too_many_pages: "اس PDF میں بہت زیادہ صفحات ہیں۔",
  too_many_parts: "اس سے بہت زیادہ فائلیں بنیں گی۔ بڑے حصے رکھیں۔",
  tool_not_available: "یہ ٹول ابھی دستیاب نہیں۔",
  tool_not_found: "یہ ٹول موجود نہیں۔",
  unlock_failed: "یہ PDF اَن لاک نہیں ہو سکی۔",
  unsupported_file_type: "یہ ٹول اس قسم کی فائل استعمال نہیں کر سکتا۔",
  url_not_allowed: "یہ ویب ایڈریس استعمال نہیں کیا جا سکتا۔",
  weak_password: "پاس ورڈ بہت کمزور ہے۔ کم از کم 4 حروف رکھیں۔",
  wrong_password: "پاس ورڈ درست نہیں۔ دوبارہ کوشش کریں۔",
  network_error: "کنکشن ٹوٹ گیا۔ اپنا انٹرنیٹ چیک کریں اور دوبارہ کوشش کریں۔",
  http_error: "سرور یہ کام نہیں کر سکا۔ دوبارہ کوشش کریں۔",
  invalid_response: "سرور کا جواب غیر متوقع تھا۔",
  aborted: "منسوخ کر دیا گیا۔",
};

/** Message to show for an error: Urdu by code (or by the exact English text), else the English message. */
export function errorText(locale: Locale, code: string | null | undefined, message: string): string {
  if (locale !== "ur") return message;
  const phrased = phraseUr(message);
  if (phrased !== message) return phrased;
  return (code && UR_BY_CODE[code]) || message;
}

export const URDU_ERROR_CODES = Object.keys(UR_BY_CODE);
