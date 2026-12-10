// Webhook for SendGrid Inbound Parse -> Postgres (MAIL_IN=postgres in pi-my-last-email).
// Runs on any platform with fetch-style handlers and a Postgres URL: Neon Functions, Cloudflare Workers + Hyperdrive,
// Vercel, Deno Deploy. It only stores the raw MIME; the bridge checks DKIM and the sender itself.
// Env: DATABASE_URL (a role that can insert into inbound), PARSE_KEY (a long random string).
// SendGrid: Settings -> Inbound Parse -> add host, URL https://<this function>/?k=<PARSE_KEY>, "Send raw" on.
import { Pool } from "pg";

const pool = new Pool({ connectionString: process.env.DATABASE_URL, max: 3 });
pool.on("error", () => {}); // an idle disconnect must not crash the isolate
const KEY = process.env.PARSE_KEY ?? "";
const field = (f: FormData, k: string) => {
  const v = f.get(k);
  return typeof v === "string" ? v : null;
};

export default {
  async fetch(req: Request): Promise<Response> {
    const u = new URL(req.url);
    if (req.method === "GET" && u.pathname === "/health") return new Response("ok");
    // A wrong or missing key gets 404, so the URL does not show that a webhook is here.
    if (req.method !== "POST" || KEY.length < 16 || u.searchParams.get("k") !== KEY) return new Response("not found", { status: 404 });
    const form = await req.formData();
    const raw = field(form, "email");
    if (!raw) return new Response("no raw email: turn on 'Send raw' in Inbound Parse", { status: 400 });
    const { rows } = await pool.query(
      "insert into inbound (envelope, dkim, spf, raw) values ($1, $2, $3, $4) returning id",
      [field(form, "envelope"), field(form, "dkim"), field(form, "SPF"), raw],
    );
    return new Response(`stored ${rows[0].id}`);
  },
};
