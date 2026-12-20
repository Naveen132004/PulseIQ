import { useMutation } from "@tanstack/react-query";
import { useState } from "react";

import { Button, ErrorMessage } from "./ui";

/** Asks once more, in place, before doing something that can't be undone. */
export function ConfirmButton({
  label,
  ariaLabel,
  question,
  keep = "Keep",
  onConfirm,
}: {
  label: string;
  ariaLabel?: string;
  question: string;
  keep?: string;
  onConfirm: () => Promise<unknown>;
}) {
  const [asking, setAsking] = useState(false);
  const run = useMutation({
    mutationFn: onConfirm,
    onSuccess: () => setAsking(false),
  });
  if (!asking) {
    return (
      <button
        type="button"
        onClick={() => setAsking(true)}
        aria-label={ariaLabel}
        className="rounded px-2 py-1 text-critical underline"
      >
        {label}
      </button>
    );
  }
  return (
    <span className="flex flex-wrap items-center gap-2">
      <span>{question}</span>
      <Button variant="danger" disabled={run.isPending} onClick={() => run.mutate()}>
        {label}
      </Button>
      <Button variant="secondary" onClick={() => setAsking(false)}>
        {keep}
      </Button>
      <ErrorMessage error={run.error} />
    </span>
  );
}
