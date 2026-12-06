import { CircleAlert } from "lucide-react";

export function LoadError({ title, message }: { title: string; message: string }) {
  return (
    <div role="alert" className="flex gap-3 rounded-panel border border-danger bg-surface p-5">
      <CircleAlert aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-danger" />
      <div>
        <h1 className="font-semibold">{title}</h1>
        <p className="mt-1 text-sm text-muted">{message}</p>
      </div>
    </div>
  );
}
