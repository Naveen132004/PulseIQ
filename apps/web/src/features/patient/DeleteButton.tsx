import { useMutation } from "@tanstack/react-query";
import { useState } from "react";

import { Button, ErrorMessage } from "../../components/ui";

/** Asks once more before deleting, in place. */
export function DeleteButton({
  name,
  onDelete,
}: {
  name: string;
  onDelete: () => Promise<unknown>;
}) {
  const [asking, setAsking] = useState(false);
  const remove = useMutation({ mutationFn: onDelete });
  if (!asking) {
    return (
      <button
        type="button"
        onClick={() => setAsking(true)}
        aria-label={`Delete ${name}`}
        className="rounded px-2 py-1 text-critical underline"
      >
        Delete
      </button>
    );
  }
  return (
    <span className="flex flex-wrap items-center gap-2">
      <span>Delete permanently?</span>
      <Button variant="danger" disabled={remove.isPending} onClick={() => remove.mutate()}>
        Delete
      </Button>
      <Button variant="secondary" onClick={() => setAsking(false)}>
        Keep
      </Button>
      <ErrorMessage error={remove.error} />
    </span>
  );
}
