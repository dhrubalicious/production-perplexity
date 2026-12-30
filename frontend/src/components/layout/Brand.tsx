import { Orbit } from "lucide-react";

export function Brand() {
  return (
    <div className="inline-flex items-center gap-3 font-semibold tracking-tight">
      <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-primary text-primary-foreground">
        <Orbit className="size-5" aria-hidden />
      </span>
      <span>Production Perplexity</span>
    </div>
  );
}
