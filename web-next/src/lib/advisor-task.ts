import { spawn } from "node:child_process";
import { readdirSync, statSync } from "node:fs";
import { homedir } from "node:os";
import path from "node:path";

const REPO_ROOT = path.resolve(process.cwd(), "..");
const ADVISOR_URL = process.env.ADVISOR_URL
  || (process.env.VERCEL_URL ? `https://${process.env.VERCEL_URL}/api/advisor` : "");
const ADVISOR_SECRET = process.env.ADVISOR_SECRET || "";

type AdvisorTaskModule = "web.site_agent" | "web.build_comparison";
type AdvisorTaskResult =
  | { ok: true; data: Record<string, unknown> }
  | { ok: false; refundable?: boolean };

function advisorResult(data: unknown): AdvisorTaskResult {
  return data && typeof data === "object" && !Array.isArray(data)
    ? { ok: true, data: data as Record<string, unknown> }
    : { ok: false };
}

function resolvePython(): string {
  if (process.env.PYTHON_BIN) return process.env.PYTHON_BIN;
  const win = process.platform === "win32";
  const names = win ? ["python.exe", "python3.exe"] : ["python3", "python"];
  const real = (candidate: string) => {
    try { return statSync(candidate).size > 0 ? candidate : null; } catch { return null; }
  };
  for (const dir of (process.env.PATH ?? "").split(path.delimiter)) {
    if (!dir || (win && dir.toLowerCase().includes("microsoft\\windowsapps"))) continue;
    for (const name of names) {
      const hit = real(path.join(dir, name));
      if (hit) return hit;
    }
  }
  if (win) {
    const local = path.join(homedir(), "AppData", "Local");
    for (const root of [path.join(local, "Programs", "Python"), process.env.ProgramFiles ?? "C:\\Program Files"]) {
      let entries: string[] = [];
      try { entries = readdirSync(root).filter((entry) => entry.toLowerCase().startsWith("python")); } catch { continue; }
      for (const entry of entries.sort().reverse()) {
        const hit = real(path.join(root, entry, "python.exe"));
        if (hit) return hit;
      }
    }
  }
  return win ? "python" : "python3";
}

async function callRemote(payload: object, timeoutMs: number): Promise<AdvisorTaskResult> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(ADVISOR_URL, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(ADVISOR_SECRET ? { "x-advisor-secret": ADVISOR_SECRET } : {}),
      },
      body: JSON.stringify(payload),
      signal: controller.signal,
    });
    if (!response.ok) return { ok: false, refundable: response.status === 404 };
    return advisorResult(await response.json());
  } catch {
    return { ok: false };
  } finally {
    clearTimeout(timer);
  }
}

function callLocal(payload: object, localModule: AdvisorTaskModule, timeoutMs: number): Promise<AdvisorTaskResult> {
  return new Promise((resolve) => {
    let child: ReturnType<typeof spawn>;
    let started = false;
    let settled = false;
    let stdout = "";
    const finish = (result: AdvisorTaskResult) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolve(result);
    };
    const timer = setTimeout(() => {
      finish({ ok: false });
      try { child.kill(); } catch { /* already settled */ }
    }, timeoutMs);
    try {
      child = spawn(resolvePython(), ["-m", localModule], {
        cwd: REPO_ROOT,
        env: { ...process.env, PYTHONUTF8: "1" },
      });
    } catch {
      finish({ ok: false, refundable: true });
      return;
    }
    child.once("spawn", () => { started = true; });
    child.once("error", () => finish({ ok: false, refundable: !started }));
    child.stdout?.on("data", (chunk) => { stdout += String(chunk); });
    child.on("close", (code) => {
      if (code !== 0) return finish({ ok: false });
      try {
        finish(advisorResult(JSON.parse(stdout)));
      } catch {
        finish({ ok: false });
      }
    });
    child.stdin?.end(JSON.stringify(payload));
  });
}

export function runAdvisorTask(
  payload: object,
  localModule: AdvisorTaskModule,
  timeoutMs: number,
): Promise<AdvisorTaskResult> {
  return ADVISOR_URL ? callRemote(payload, timeoutMs) : callLocal(payload, localModule, timeoutMs);
}
