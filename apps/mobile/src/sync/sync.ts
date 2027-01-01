/** Reads what is new in Health Connect and sends it to PulseIQ. */

import { getChanges, readRecords } from "react-native-health-connect";

import { allowed, connect, WINDOW_DAYS, type DataType } from "../health/healthConnect.ts";
import { Disconnected, load, save, send, type Connection } from "./connection.ts";
import { batches, convert, SERVER_TYPES, type HealthRecord, type SyncRecord } from "./records.ts";

const DAY = 86_400_000;
/** Apps often write a day's sleep or steps late, so the last days are read again every time. */
const AGAIN_DAYS = 3;
const MAX_PAGES = 100;

export type Trigger = "manual" | "background";
export type Outcome = { added: number; updated: number; duplicates: number; rejected: number };
type Failure = "permission_missing" | "health_connect_unavailable" | "read_failed";

export class SyncError extends Error {
  readonly code: Failure;
  constructor(code: Failure, message: string) {
    super(message);
    this.code = code;
  }
}

/** Tells PulseIQ what the owner allows, so the website can show it. */
export async function reportState(connection: Connection): Promise<void> {
  const { types, background } = await allowed();
  await send(connection, "PUT", "/state", { permissions: types.map((type) => SERVER_TYPES[type]), background });
}

async function readSince(type: DataType, since: number): Promise<SyncRecord[]> {
  const found: SyncRecord[] = [];
  let pageToken: string | undefined;
  for (let page = 0; page < MAX_PAGES; page += 1) {
    const result = await readRecords(type, {
      timeRangeFilter: { operator: "after", startTime: new Date(since).toISOString() },
      pageSize: 1000,
      pageToken,
    });
    for (const record of result.records) found.push(...convert(type, record as unknown as HealthRecord));
    pageToken = result.pageToken || undefined;
    if (!pageToken) return found;
  }
  throw new SyncError("read_failed", "There are too many records to read at once. Try again later.");
}

/** Records deleted from Health Connect since the last sync, and the token for the next one. */
async function deletions(connection: Connection, types: DataType[]) {
  const wanted = [...types].sort();
  const same = connection.changes?.types.join() === wanted.join();
  const removed: string[] = [];
  let token = same ? connection.changes?.token : undefined;
  if (token) {
    for (;;) {
      const result = await getChanges({ changesToken: token });
      if (result.changesTokenExpired) {
        token = undefined;
        break;
      }
      removed.push(...result.deletionChanges.map((change) => change.recordId));
      token = result.nextChangesToken;
      if (!result.hasMore) break;
    }
  }
  token ??= (await getChanges({ recordTypes: wanted })).nextChangesToken;
  return { removed, changes: { token, types: wanted } };
}

async function collect(connection: Connection) {
  if ((await connect()) !== "ready") {
    throw new SyncError("health_connect_unavailable", "Health Connect isn't available on this phone.");
  }
  const { types } = await allowed();
  if (types.length === 0) {
    throw new SyncError("permission_missing", "Choose what PulseIQ may read first.");
  }
  try {
    // Asked before reading, so a change made meanwhile is seen next time instead of missed.
    const { removed, changes } = await deletions(connection, types);
    const sameTypes = connection.changes?.types.join() === changes.types.join();
    const last = sameTypes && connection.lastSync ? Date.parse(connection.lastSync) : 0;
    const since = Math.max(last - AGAIN_DAYS * DAY, Date.now() - WINDOW_DAYS * DAY);
    const records: SyncRecord[] = [];
    for (const type of types) records.push(...(await readSince(type, since)));
    return { records, removed, changes };
  } catch (error) {
    if (error instanceof SyncError) throw error;
    throw new SyncError("read_failed", "Health Connect couldn't be read. Try again in a minute.");
  }
}

let running: Promise<Outcome> | undefined;

/** Only one sync runs at a time. A second caller gets the result of the first. */
export function syncNow(trigger: Trigger): Promise<Outcome> {
  running ??= run(trigger).finally(() => {
    running = undefined;
  });
  return running;
}

async function run(trigger: Trigger): Promise<Outcome> {
  const connection = await load();
  if (!connection) throw new Disconnected();
  const startedAt = new Date().toISOString();
  let found: Awaited<ReturnType<typeof collect>>;
  try {
    found = await collect(connection);
  } catch (error) {
    if (error instanceof SyncError) {
      await send(connection, "POST", "/sync/failed", { trigger, error: error.code }).catch(() => undefined);
    }
    throw error;
  }
  await reportState(connection);
  const total: Outcome = { added: 0, updated: 0, duplicates: 0, rejected: 0 };
  const groups = batches(found.records);
  const removals = Math.ceil(found.removed.length / 1000);
  for (let index = 0; index < Math.max(groups.length, removals, 1); index += 1) {
    const answer = (await send(connection, "POST", "/sync", {
      trigger,
      records: groups[index] ?? [],
      removed: found.removed.slice(index * 1000, (index + 1) * 1000),
    })) as { added: number; updated: number; duplicates: number; rejected: Record<string, number> };
    total.added += answer.added;
    total.updated += answer.updated;
    total.duplicates += answer.duplicates;
    total.rejected += Object.values(answer.rejected).reduce((sum, count) => sum + count, 0);
  }
  // Saved only after everything arrived, so a sync that stopped half-way is repeated in full.
  if (await load()) await save({ ...connection, lastSync: startedAt, changes: found.changes });
  return total;
}
