import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router";

const PAUSE_MS = 300;

/** Filters kept in the address, so a link or the back button brings a search back. */
export function useFilters() {
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const [typed, setTyped] = useState(q);
  const [known, setKnown] = useState(q);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);
  // The address changed by itself, for example with the back button.
  if (known !== q) {
    setKnown(q);
    if (typed.trim() !== q) setTyped(q);
  }
  const set = (name: string, value: string) =>
    setParams(
      (before) => {
        const next = new URLSearchParams(before);
        if (value) next.set(name, value);
        else next.delete(name);
        return next;
      },
      { replace: true },
    );
  return {
    query: params.toString(),
    value: (name: string) => params.get(name) ?? "",
    set,
    clear: () => {
      clearTimeout(timer.current);
      setParams({});
    },
    /** For the search box: waits for a pause in the typing. */
    search: {
      value: typed,
      onChange: (event: { target: { value: string } }) => {
        const text = event.target.value;
        setTyped(text);
        clearTimeout(timer.current);
        timer.current = setTimeout(() => set("q", text.trim()), PAUSE_MS);
      },
    },
  };
}
