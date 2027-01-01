import { useState } from "react";

import type { Schemas } from "../../api/client";
import { useGet } from "../../api/hooks";
import { formatDateTime } from "../../components/format";
import { Button, Loaded } from "../../components/ui";
import { formatValue, type Metric } from "../health/metrics";
import { describeWhere } from "./origins";

const AT_ONCE = 20;

/** Every stored reading of one kind with its time and source, newest first. */
export function SingleReadings({ metric }: { metric: Metric }) {
  const [rows, setRows] = useState(AT_ONCE);
  const single = useGet<Schemas["MeasurementOut"][]>(
    `/patient/health/measurements?metric=${metric}&count=${rows}`,
  );
  return (
    <Loaded query={single}>
      {(items) =>
        items.length === 0 ? (
          <p className="text-muted">None stored.</p>
        ) : (
          <>
            <ul className="divide-y divide-line">
              {items.map((item) => (
                <li key={item.id} className="flex flex-wrap justify-between gap-x-4 py-2">
                  <span>
                    <span className="font-medium">
                      {formatValue(item.metric, item.value, item.unit)}
                    </span>{" "}
                    <span className="text-muted">{describeWhere(item.where)}</span>
                  </span>
                  <span className="text-muted">{formatDateTime(item.start_at)}</span>
                </li>
              ))}
            </ul>
            {items.length === rows && rows < 100 && (
              <Button className="mt-3" variant="secondary" onClick={() => setRows(rows + AT_ONCE)}>
                Show more
              </Button>
            )}
          </>
        )
      }
    </Loaded>
  );
}
