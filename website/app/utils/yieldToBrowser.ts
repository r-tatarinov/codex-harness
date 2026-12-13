export async function yieldToBrowser(): Promise<void> {
  if ("scheduler" in window && "yield" in window.scheduler)
    await window.scheduler.yield();
}
