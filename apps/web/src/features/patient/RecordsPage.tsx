import { useInfiniteQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api, send, unwrap, type Schemas } from "../../api/client";
import { formatDate, formValues } from "../../components/format";
import { linkButton } from "../../components/styles";
import { Button, ErrorMessage, Loaded, Section } from "../../components/ui";
import { DeleteButton } from "./DeleteButton";
import { categories, ReportForm } from "./ReportForm";

type Report = Schemas["ReportOut"];
interface Filter {
  q?: string;
  category?: Schemas["ReportCategory"];
}

const formatSize = (bytes: number) =>
  bytes < 1024 * 1024
    ? `${Math.max(1, Math.round(bytes / 1024))} KB`
    : `${(bytes / 1024 / 1024).toFixed(1)} MB`;

async function download(report: Report) {
  const response = await send("GET", `/patient/records/${report.id}/content`);
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = report.filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

function ReportRow({ report }: { report: Report }) {
  const client = useQueryClient();
  const [editing, setEditing] = useState(false);
  const open = useMutation({ mutationFn: () => download(report) });
  if (editing) return <ReportForm report={report} onDone={() => setEditing(false)} />;
  return (
    <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
      <div className="min-w-0 flex-1 basis-60 break-words">
        <p className="font-medium">{report.title}</p>
        <p className="text-muted">
          {categories.find(([value]) => value === report.category)?.[1]} ·{" "}
          {formatDate(report.report_date)} · {report.filename}, {formatSize(report.size_bytes)}
        </p>
        {report.description && <p className="whitespace-pre-line">{report.description}</p>}
        <ErrorMessage error={open.error} />
      </div>
      <div className="flex flex-wrap items-center gap-1">
        <button
          type="button"
          disabled={open.isPending}
          onClick={() => open.mutate()}
          aria-label={`Download ${report.title}`}
          className={linkButton}
        >
          {open.isPending ? "Downloading…" : "Download"}
        </button>
        <button
          type="button"
          onClick={() => setEditing(true)}
          aria-label={`Edit ${report.title}`}
          className={linkButton}
        >
          Edit
        </button>
        <DeleteButton
          name={report.title}
          onDelete={async () => {
            await send("DELETE", `/patient/records/${report.id}`);
            await client.invalidateQueries({ queryKey: ["patient", "records"] });
          }}
        />
      </div>
    </div>
  );
}

function SearchForm({ onSearch }: { onSearch: (filter: Filter) => void }) {
  const control = "mt-1 block rounded-md border border-slate-400 bg-surface px-3 py-2";
  return (
    <form
      role="search"
      className="flex flex-wrap items-end gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        const { q, category } = formValues(event.currentTarget);
        onSearch({
          q: (q as string | null) ?? undefined,
          category: (category as Filter["category"] | null) ?? undefined,
        });
      }}
    >
      <label className="min-w-0 flex-1 basis-52 font-medium">
        Search title or description
        <input type="search" name="q" maxLength={100} className={`${control} w-full font-normal`} />
      </label>
      <label className="font-medium">
        Type
        <select name="category" className={`${control} font-normal`}>
          <option value="">All types</option>
          {categories.map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <Button type="submit" variant="secondary">
        Search
      </Button>
    </form>
  );
}

export function RecordsPage() {
  const [uploading, setUploading] = useState(false);
  const [filter, setFilter] = useState<Filter>({});
  const reports = useInfiniteQuery({
    queryKey: ["patient", "records", filter],
    initialPageParam: undefined as string | undefined,
    queryFn: ({ pageParam }) =>
      unwrap(
        api.GET("/api/v1/patient/records", {
          params: { query: { ...filter, cursor: pageParam } },
        }),
      ),
    getNextPageParam: (page) => page.next_cursor ?? undefined,
  });

  return (
    <>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">Medical records</h1>
        {!uploading && <Button onClick={() => setUploading(true)}>Upload report</Button>}
      </div>
      <div className="space-y-5">
        {uploading && (
          <Section title="Upload a report">
            <ReportForm onDone={() => setUploading(false)} />
          </Section>
        )}
        <SearchForm onSearch={setFilter} />
        <Loaded query={reports}>
          {({ pages }) => {
            const items = pages.flatMap((page) => page.items);
            if (items.length === 0) {
              return (
                <p className="text-muted">
                  {filter.q || filter.category
                    ? "No reports match this search."
                    : "No reports yet. Upload a lab result, prescription or scan to keep it here."}
                </p>
              );
            }
            return (
              <ul className="divide-y divide-line rounded-md border border-line bg-surface px-5">
                {items.map((report) => (
                  <li key={report.id} className="py-4">
                    <ReportRow report={report} />
                  </li>
                ))}
              </ul>
            );
          }}
        </Loaded>
        {reports.hasNextPage && (
          <Button
            variant="secondary"
            disabled={reports.isFetchingNextPage}
            onClick={() => void reports.fetchNextPage()}
          >
            {reports.isFetchingNextPage ? "Loading…" : "Show more"}
          </Button>
        )}
      </div>
    </>
  );
}
