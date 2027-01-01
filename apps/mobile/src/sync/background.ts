/** Syncing while the app is closed. Android decides the exact time and needs battery and internet. */

import * as BackgroundTask from "expo-background-task";
import * as TaskManager from "expo-task-manager";

import { allowed } from "../health/healthConnect.ts";
import { load } from "./connection.ts";
import { syncNow } from "./sync.ts";

const TASK = "pulseiq-sync";
export const EVERY_MINUTES = 60;

// Must run when the file loads: Android starts the app without showing any screen.
TaskManager.defineTask(TASK, async () => {
  try {
    if (await load()) await syncNow("background");
    return BackgroundTask.BackgroundTaskResult.Success;
  } catch {
    return BackgroundTask.BackgroundTaskResult.Failed;
  }
});

/** Turns background syncing on or off to match the connection and what the owner allows. */
export async function matchBackground(connected: boolean): Promise<boolean> {
  const status = await BackgroundTask.getStatusAsync();
  const wanted =
    connected && status === BackgroundTask.BackgroundTaskStatus.Available && (await allowed()).background;
  const registered = await TaskManager.isTaskRegisteredAsync(TASK);
  if (wanted && !registered) await BackgroundTask.registerTaskAsync(TASK, { minimumInterval: EVERY_MINUTES });
  if (!wanted && registered) await BackgroundTask.unregisterTaskAsync(TASK);
  return wanted;
}
