import { computed, ref, shallowRef } from "vue";
import { registerSW } from "virtual:pwa-register";

interface InstallPrompt extends Event {
  prompt: () => Promise<unknown>;
}

export const launchCommand =
  location.port === "8765"
    ? "codex-harness ui"
    : `codex-harness ui --port ${location.port || "80"}`;

const prompt = shallowRef<InstallPrompt | null>(null);
const standalone = matchMedia("(display-mode: standalone)");
export const installed = ref(
  standalone.matches ||
    ("standalone" in navigator && navigator.standalone === true),
);
export const canInstall = computed(() => !installed.value && !!prompt.value);
export const updateAvailable = ref(false);
export const offlineReady = ref(false);
export const registrationFailed = ref(!("serviceWorker" in navigator));

export async function checkUpdate(): Promise<void> {
  if (!("serviceWorker" in navigator)) return;
  try {
    const registration = await navigator.serviceWorker.getRegistration();
    await registration?.update();
  } catch {
    registrationFailed.value = !offlineReady.value;
  }
}

function canPrompt(event: Event): event is InstallPrompt {
  return "prompt" in event && typeof event.prompt === "function";
}

window.addEventListener("beforeinstallprompt", (event) => {
  if (canPrompt(event)) {
    event.preventDefault();
    prompt.value = event;
  }
});

standalone.addEventListener("change", (event) => {
  installed.value = event.matches;
});

window.addEventListener("appinstalled", () => {
  installed.value = true;
  prompt.value = null;
});

export async function install(): Promise<void> {
  const deferred = prompt.value;
  prompt.value = null;
  await deferred?.prompt();
}

export const updateApp = registerSW({
  immediate: true,
  onNeedRefresh() {
    updateAvailable.value = true;
  },
  onOfflineReady() {
    offlineReady.value = true;
  },
  onRegisteredSW(...args) {
    offlineReady.value = !!args[1]?.active;
    if (args[1]?.waiting) updateAvailable.value = true;
  },
  onRegisterError() {
    registrationFailed.value = true;
  },
});
