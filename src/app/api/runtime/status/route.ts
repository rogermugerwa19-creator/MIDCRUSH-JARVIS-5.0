import { createRuntimeStatusHandler } from "./handler";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export const GET = createRuntimeStatusHandler(() => process.env);
