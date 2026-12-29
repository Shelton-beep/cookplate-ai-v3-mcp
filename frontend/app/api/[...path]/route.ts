import { NextRequest } from "next/server";

type Context = { params: Promise<{ path: string[] }> };
const allowed: Record<string, string[]> = {
  GET: [
    "inventory",
    "plans/latest",
    "plan/status",
    "plan/events",
    "auth/me",
    "auth/team",
  ],
  PUT: ["inventory"],
  POST: [
    "scan",
    "plan",
    "feedback",
    "auth/begin",
    "auth/finish",
    "auth/logout",
    "auth/organization",
    "auth/team",
    "auth/respond",
  ],
};

async function proxy(req: NextRequest, { params }: Context) {
  const endpoint = (await params).path.join("/");
  if (!allowed[req.method]?.includes(endpoint))
    return new Response(null, { status: 404 });
  const origin = process.env.COOKPLATE_ORIGIN || "http://localhost:3000";
  const write = req.method !== "GET";
  if (
    write &&
    (req.headers.get("origin") !== origin ||
      req.headers.get("x-cookplate") !== "1")
  )
    return new Response(null, { status: 403 });
  const length = Number(req.headers.get("content-length"));
  if (
    write &&
    (!req.headers.has("content-length") ||
      !Number.isSafeInteger(length) ||
      length < 0 ||
      length > (endpoint === "scan" ? 51 * 1024 * 1024 : 256 * 1024))
  )
    return new Response(null, { status: 413 });
  try {
    const url = new URL(
      (process.env.BACKEND_URL || "http://127.0.0.1:8000") + "/" + endpoint,
    );
    url.search = req.nextUrl.search;
    const prefix = origin.startsWith("https:") ? "__Host-cp_" : "cp_";
    const cookie = ["session", "challenge"]
      .map((key) => req.cookies.get(prefix + key))
      .filter((c) => c && /^[A-Za-z0-9_-]{43}$/.test(c.value))
      .map((c) => c!.name + "=" + c!.value)
      .join("; ");
    const response = await fetch(url, {
      method: req.method,
      redirect: "error",
      headers: {
        "Content-Type": req.headers.get("content-type") || "application/json",
        Cookie: cookie,
        ...(write ? { Origin: origin, "X-CookPlate": "1" } : {}),
      },
      body: write ? await req.arrayBuffer() : undefined,
      cache: "no-store",
      signal: AbortSignal.any([req.signal, AbortSignal.timeout(500000)]),
    });
    const headers = new Headers({
      "Content-Type":
        response.headers.get("content-type") || "application/json",
      "Cache-Control": "no-store, no-transform",
      "X-Accel-Buffering": "no",
      "X-Content-Type-Options": "nosniff",
    });
    if (endpoint.startsWith("auth/"))
      for (const value of response.headers.getSetCookie())
        headers.append("Set-Cookie", value);
    return new Response(response.body, { status: response.status, headers });
  } catch {
    return Response.json(
      { detail: "Please try again in a moment." },
      { status: 503 },
    );
  }
}
export const GET = proxy;
export const PUT = proxy;
export const POST = proxy;
