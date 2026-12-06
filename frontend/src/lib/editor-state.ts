/** Editor objects + undo/redo history. Coordinates are page fractions (top-left origin). */

export type EditTool =
  | "select" | "text" | "rect" | "ellipse" | "highlight" | "draw" | "image"
  | "field-text" | "field-checkbox" | "field-radio" | "field-dropdown";

export interface TextObj { type: "text"; page: number; x: number; y: number; text: string; size: number; color: string; font: "sans" | "serif" | "mono" }
export interface BoxObj {
  type: "rect" | "ellipse" | "highlight" | "image";
  page: number; x: number; y: number; width: number; height: number;
  color: string; fill: string | null; stroke_width: number; opacity: number; data?: string | null;
}
export interface PathObj { type: "path"; page: number; points: [number, number][]; color: string; stroke_width: number }
export type FieldKind = "text" | "checkbox" | "radio" | "dropdown";
/** A form field placed in the form builder (Create PDF form). */
export interface FieldObj {
  type: "field"; kind: FieldKind;
  page: number; x: number; y: number; width: number; height: number;
  name: string; options: string[]; value: string; multiline: boolean;
}
export type EditObj = TextObj | BoxObj | PathObj | FieldObj;

export interface EditorState {
  objects: EditObj[];
  past: EditObj[][];
  future: EditObj[][];
  selected: number | null;
}

export type EditorAction =
  | { type: "add"; object: EditObj }
  | { type: "update"; index: number; patch: Partial<EditObj>; commit?: boolean }
  | { type: "commit" }
  | { type: "delete"; index: number }
  | { type: "select"; index: number | null }
  | { type: "undo" }
  | { type: "redo" }
  | { type: "reset"; objects?: EditObj[] };

export const emptyEditor: EditorState = { objects: [], past: [], future: [], selected: null };
const HISTORY = 100;

function record(state: EditorState, objects: EditObj[], selected: number | null): EditorState {
  return { objects, past: [...state.past, state.objects].slice(-HISTORY), future: [], selected };
}

export function editorReducer(state: EditorState, action: EditorAction): EditorState {
  switch (action.type) {
    case "add":
      return record(state, [...state.objects, action.object], state.objects.length);
    case "update": {
      const objects = state.objects.map((o, i) => (i === action.index ? ({ ...o, ...action.patch } as EditObj) : o));
      // Drags send many updates; only the first one of a gesture goes to history.
      return action.commit ? record(state, objects, state.selected) : { ...state, objects };
    }
    case "commit":
      return state;
    case "delete":
      return record(state, state.objects.filter((_, i) => i !== action.index), null);
    case "select":
      return { ...state, selected: action.index };
    case "undo": {
      const previous = state.past[state.past.length - 1];
      if (!previous) return state;
      return { objects: previous, past: state.past.slice(0, -1), future: [state.objects, ...state.future], selected: null };
    }
    case "redo": {
      const next = state.future[0];
      if (!next) return state;
      return { objects: next, past: [...state.past, state.objects], future: state.future.slice(1), selected: null };
    }
    case "reset":
      return { ...emptyEditor, objects: action.objects ?? [] };
  }
}

/** Bounding box of any object, in fractions (for selection outlines and hit tests). */
export function bounds(o: EditObj): { x: number; y: number; width: number; height: number } {
  if (o.type === "path") {
    const xs = o.points.map((p) => p[0]);
    const ys = o.points.map((p) => p[1]);
    return { x: Math.min(...xs), y: Math.min(...ys), width: Math.max(...xs) - Math.min(...xs), height: Math.max(...ys) - Math.min(...ys) };
  }
  if (o.type === "text") {
    const lines = o.text.split("\n");
    const longest = Math.max(...lines.map((l) => l.length), 1);
    return { x: o.x, y: o.y, width: (longest * o.size * 0.55) / 600, height: (lines.length * o.size * 1.2) / 800 };
  }
  return { x: o.x, y: o.y, width: o.width, height: o.height };
}

/** Move any object by dx, dy (fractions), kept on the page. */
export function moved(o: EditObj, dx: number, dy: number): Partial<EditObj> {
  const clamp = (v: number) => Math.min(1, Math.max(0, v));
  if (o.type === "path") return { points: o.points.map(([x, y]) => [clamp(x + dx), clamp(y + dy)] as [number, number]) };
  return { x: clamp(o.x + dx), y: clamp(o.y + dy) };
}

/** Normalize a drag rectangle (any direction) into x, y, width, height. */
export function rectFrom(x0: number, y0: number, x1: number, y1: number) {
  const clamp = (v: number) => Math.min(1, Math.max(0, v));
  const [a, b, c, d] = [clamp(x0), clamp(y0), clamp(x1), clamp(y1)];
  return { x: Math.min(a, c), y: Math.min(b, d), width: Math.abs(c - a), height: Math.abs(d - b) };
}
