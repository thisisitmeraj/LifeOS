type RouteContext = {
    params: Promise<{ path: string[] }>;
};

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

async function intakeBody(request: Request) {
    const limit = 10 * 1024 * 1024;
    if (Number(request.headers.get("content-length")) > limit) return null;
    const reader = request.body?.getReader();
    if (!reader) return undefined;
    const chunks: BlobPart[] = [];
    let size = 0;
    while (true) {
        const { done, value } = await reader.read();
        if (done) return new Blob(chunks);
        size += value.byteLength;
        if (size > limit) {
            void reader.cancel().catch(() => {});
            return null;
        }
        chunks.push(value.slice());
    }
}

async function proxyRequest(
    request: Request,
    context: RouteContext,
): Promise<Response> {
    const portNumber = Number(process.env.LIFEOS_FRONTEND_PORT ?? "3000");
    if (!Number.isInteger(portNumber) || portNumber < 1 || portNumber > 65535) {
        return Response.json({ detail: "Invalid frontend port." }, { status: 503 });
    }

    const host = request.headers.get("host")?.toLowerCase();
    const hosts = [`localhost:${portNumber}`, `127.0.0.1:${portNumber}`];
    if (portNumber === 80) hosts.push("localhost", "127.0.0.1");
    if (!host || !hosts.includes(host)) {
        return Response.json({ detail: "Invalid Host header." }, { status: 400 });
    }

    const origin = request.headers.get("origin");
    const write = !["GET", "HEAD"].includes(request.method);
    const fetchSite = request.headers.get("sec-fetch-site");
    if (((origin !== null || write) && origin !== new URL(`http://${host}`).origin)
        || (fetchSite !== null && !["same-origin", "none"].includes(fetchSite))) {
        return Response.json({ detail: "Invalid request origin." }, { status: 403 });
    }

    const token = process.env.LIFEOS_LOCAL_API_TOKEN;

    if (!token) {
        return Response.json(
            { detail: "Local API authentication is unavailable." },
            { status: 503 },
        );
    }

    const port = process.env.LIFEOS_BACKEND_PORT ?? "8000";

    if (!/^\d{1,5}$/.test(port) || Number(port) < 1 || Number(port) > 65535) {
        return Response.json(
            { detail: "Backend configuration is invalid." },
            { status: 503 },
        );
    }

    const { path } = await context.params;

    if (!path || path.length === 0) {
        return Response.json(
            { detail: "Backend path is required." },
            { status: 400 },
        );
    }

    const pathname = path.map(encodeURIComponent).join("/");
    const search = new URL(request.url).search;
    const upstreamUrl = `http://127.0.0.1:${port}/${pathname}${search}`;

    const headers = new Headers();
    headers.set("X-LifeOS-Token", token);

    const contentType = request.headers.get("content-type");
    const accept = request.headers.get("accept");

    if (contentType) headers.set("content-type", contentType);
    if (accept) headers.set("accept", accept);

    try {
        let body;
        if (write) {
            body = path.join("/").startsWith("api/v1/intake/")
                ? await intakeBody(request)
                : await request.arrayBuffer();
            if (body === null) {
                return Response.json(
                    { detail: "Intake requests must be at most 10 MiB." },
                    { status: 413, headers: { "cache-control": "no-store" } },
                );
            }
        }

        const upstream = await fetch(upstreamUrl, {
            method: request.method,
            headers,
            body,
            cache: "no-store",
            redirect: "manual",
        });

        const responseHeaders = new Headers();
        const upstreamContentType = upstream.headers.get("content-type");
        const contentDisposition = upstream.headers.get("content-disposition");

        if (upstreamContentType) {
            responseHeaders.set("content-type", upstreamContentType);
        }

        if (contentDisposition) {
            responseHeaders.set("content-disposition", contentDisposition);
        }

        responseHeaders.set("cache-control", "no-store");

        const responseBody =
            request.method === "HEAD" ||
            [204, 205, 304].includes(upstream.status)
                ? null
                : await upstream.arrayBuffer();

        return new Response(responseBody, {
            status: upstream.status,
            headers: responseHeaders,
        });
    } catch {
        return Response.json(
            { detail: "The local backend could not be reached." },
            { status: 502 },
        );
    }
}

export async function GET(request: Request, context: RouteContext) {
    return proxyRequest(request, context);
}

export async function HEAD(request: Request, context: RouteContext) {
    return proxyRequest(request, context);
}

export async function POST(request: Request, context: RouteContext) {
    return proxyRequest(request, context);
}

export async function PUT(request: Request, context: RouteContext) {
    return proxyRequest(request, context);
}

export async function PATCH(request: Request, context: RouteContext) {
    return proxyRequest(request, context);
}

export async function DELETE(request: Request, context: RouteContext) {
    return proxyRequest(request, context);
}
