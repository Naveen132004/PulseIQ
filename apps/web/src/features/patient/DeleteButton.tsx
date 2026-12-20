import { ConfirmButton } from "../../components/ConfirmButton";

export function DeleteButton({
  name,
  onDelete,
}: {
  name: string;
  onDelete: () => Promise<unknown>;
}) {
  return (
    <ConfirmButton
      label="Delete"
      ariaLabel={`Delete ${name}`}
      question="Delete permanently?"
      onConfirm={onDelete}
    />
  );
}
