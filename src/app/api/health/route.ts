import { NextResponse } from "next/server";

export async function GET() {
  return NextResponse.json(
    {
      status: "ok",
      app: "midcrush-jarvis-5.0"
    },
    {
      headers: {
        "Cache-Control": "no-store"
      }
    }
  );
}
