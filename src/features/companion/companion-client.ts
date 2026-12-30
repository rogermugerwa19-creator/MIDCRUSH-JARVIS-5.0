import type { AppId } from "./types";

export const DEFAULT_COMPANION_URL = "http://127.0.0.1:8765";
export const COMPANION_TOKEN_HEADER = "x-jarvis-companion-token";

export type CompanionState = "unpaired" | "connecting" | "connected" | "disconnected" | "error";
export type CompanionApp = Readonly<{ id: AppId; name: string; running: boolean }>;
export type CompanionStatus = Readonly<{ state: CompanionState; message: string; apps: CompanionApp[] }>;
export type CompanionClientOptions = Readonly<{
  token?: string;
  baseUrl?: string;
  fetcher?: (url: string, init?: RequestInit) => Promise<Response>;
}>;
export type OpenCompanionAppOptions = Readonly<{
  appId: AppId;
  token: string;
  baseUrl?: string;
  fetcher?: (url: string, init?: RequestInit) => Promise<Response>;
}>;
export type OpenCompanionAppResult = Readonly<{ appId: AppId; status: "started" | "already_running" }>;

export class CompanionClientError extends Error {
  constructor(message: string, readonly status?: number) {
    super(message);
    this.name = "CompanionClientError";
  }
}

function normalizeCompanionUrl(value: string): string {
  let parsed: URL;
  try {
    parsed = new URL(value);
  } catch {
    throw new CompanionClientError("Companion URL is invalid.");
  }
  if (
    parsed.protocol !== "http:" ||
    !["localhost", "127.0.0.1"].includes(parsed.hostname) ||
    (parsed.pathname !== "/" && parsed.pathname !== "") ||
    parsed.search ||
    parsed.hash
  ) {
    throw new CompanionClientError("JARVIS connects only to a loopback companion address.");
  }
  return parsed.origin;
}

async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isCompanionApp(value: unknown): value is CompanionApp {
  return isRecord(value)
    && typeof value.id === "string"
    && ["notepad", "calculator", "browser"].includes(value.id)
    && typeof value.name === "string"
    && typeof value.running === "boolean";
}

function getFetcher(fetcher?: (url: string, init?: RequestInit) => Promise<Response>) {
  return fetcher ?? ((url, init) => fetch(url, init));
}

export async function checkCompanionStatus(options: CompanionClientOptions = {}): Promise<CompanionStatus> {
  const baseUrl = normalizeCompanionUrl(options.baseUrl ?? DEFAULT_COMPANION_URL);
  const fetcher = getFetcher(options.fetcher);

  let healthResponse: Response;
  try {
    healthResponse = await fetcher(`${baseUrl}/v1/health`, {
      method: "GET",
      cache: "no-store"
    });
  } catch {
    return {
      state: "disconnected",
      message: "The local JARVIS companion could not be reached.",
      apps: []
    };
  }

  const healthBody = await readJson(healthResponse);
  if (
    !healthResponse.ok ||
    !isRecord(healthBody) ||
    healthBody.status !== "ok" ||
    healthBody.companion !== "midcrush-jarvis-companion"
  ) {
    return {
      state: "error",
      message: "The service at the local companion address is not a recognized JARVIS companion.",
      apps: []
    };
  }

  const token = options.token?.trim();
  if (!token) {
    return {
      state: "unpaired",
      message: "The companion is running. Enter its one-time pairing token to connect.",
      apps: []
    };
  }

  let appsResponse: Response;
  try {
    appsResponse = await fetcher(`${baseUrl}/v1/apps`, {
      method: "GET",
      headers: { [COMPANION_TOKEN_HEADER]: token },
      cache: "no-store"
    });
  } catch {
    return {
      state: "disconnected",
      message: "The companion connection was interrupted while checking the pairing token.",
      apps: []
    };
  }

  const appsBody = await readJson(appsResponse);
  if (appsResponse.status === 401 || appsResponse.status === 403) {
    return {
      state: "error",
      message: "The companion rejected this pairing token or browser origin.",
      apps: []
    };
  }
  if (!appsResponse.ok || !isRecord(appsBody) || !Array.isArray(appsBody.apps)) {
    return {
      state: "error",
      message: "The companion returned an invalid app status response.",
      apps: []
    };
  }

  const apps = appsBody.apps.filter(isCompanionApp);
  if (apps.length !== appsBody.apps.length) {
    return {
      state: "error",
      message: "The companion returned an invalid app list.",
      apps: []
    };
  }

  return {
    state: "connected",
    message: "JARVIS is connected to the Windows companion.",
    apps
  };
}

export async function openCompanionApp(options: OpenCompanionAppOptions): Promise<OpenCompanionAppResult> {
  const token = options.token.trim();
  if (!token) {
    throw new CompanionClientError("Pair the Windows companion before opening an app.", 401);
  }

  const baseUrl = normalizeCompanionUrl(options.baseUrl ?? DEFAULT_COMPANION_URL);
  const fetcher = getFetcher(options.fetcher);
  let response: Response;

  try {
    response = await fetcher(`${baseUrl}/v1/apps/open`, {
      method: "POST",
      headers: {
        "content-type": "application/json",
        [COMPANION_TOKEN_HEADER]: token
      },
      body: JSON.stringify({ appId: options.appId }),
      cache: "no-store"
    });
  } catch {
    throw new CompanionClientError("The Windows companion could not be reached.");
  }

  const body = await readJson(response);
  if (!response.ok) {
    const message = response.status === 401 || response.status === 403
      ? "The Windows companion rejected the pairing token or browser origin."
      : "The Windows companion could not open the requested app.";
    throw new CompanionClientError(message, response.status);
  }

  if (
    !isRecord(body) ||
    body.appId !== options.appId ||
    (body.status !== "started" && body.status !== "already_running")
  ) {
    throw new CompanionClientError("The Windows companion returned an invalid app launch response.");
  }

  return { appId: options.appId, status: body.status };
}
