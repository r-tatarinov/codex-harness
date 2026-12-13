export async function yieldToBrowser(): Promise<void> {
  if (
    import.meta.client &&
    "scheduler" in window &&
    "yield" in window.scheduler
  )
    await window.scheduler.yield();
}
