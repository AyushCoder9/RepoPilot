// Server-side relay to the FastAPI backend. Keeps API_URL private, avoids
// CORS, and streams SSE bodies through untouched.

import { NextRequest } from "next/server";

const API_URL = process.env.API_URL ?? "http://localhost:8000";

async function relay(req: NextRequest, path: string[]): Promise<Response> {
  const target = `${API_URL}/api/v1/${path.join("/")}${req.nextUrl.search}`;
  const res = await fetch(target, {
    method: req.method,
    headers: {
      "content-type": req.headers.get("content-type") ?? "application/json",
    },
    body:
      req.method === "GET" || req.method === "HEAD"
        ? undefined
        : await req.text(),
    // @ts-expect-error duplex is required by node fetch for streamed bodies
    duplex: "half",
    cache: "no-store",
  });
  return new Response(res.body, {
    status: res.status,
    headers: {
      "content-type": res.headers.get("content-type") ?? "application/json",
      "cache-control": "no-cache",
    },
  });
}

type Ctx = { params: Promise<{ path: string[] }> };

export async function GET(req: NextRequest, ctx: Ctx) {
  return relay(req, (await ctx.params).path);
}

export async function POST(req: NextRequest, ctx: Ctx) {
  return relay(req, (await ctx.params).path);
}

export async function PATCH(req: NextRequest, ctx: Ctx) {
  return relay(req, (await ctx.params).path);
}
