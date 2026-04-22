import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

function usage() {
  console.error(`Usage:
  node .agents/scripts/windows-browser-regression.mjs --target-url <url> [--script <file>] [--cdp-origin <origin>] [--timeout-ms <ms>]

Options:
  --target-url <url>   需要打开的目标地址。必填。
  --script <file>      可选。导出 default 或 run() 的 ESM 脚本。
  --cdp-origin <url>   CDP HTTP 入口。默认 http://127.0.0.1:9222
  --timeout-ms <ms>    导航超时。默认 30000
`);
}

function parseArgs(argv) {
  const result = {
    cdpOrigin: "http://127.0.0.1:9222",
    timeoutMs: 30000,
    script: "",
    targetUrl: "",
  };

  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--target-url") {
      result.targetUrl = argv[i + 1] || "";
      i += 1;
    } else if (arg === "--script") {
      result.script = argv[i + 1] || "";
      i += 1;
    } else if (arg === "--cdp-origin") {
      result.cdpOrigin = argv[i + 1] || "";
      i += 1;
    } else if (arg === "--timeout-ms") {
      result.timeoutMs = Number(argv[i + 1] || "30000");
      i += 1;
    } else if (arg === "-h" || arg === "--help") {
      usage();
      process.exit(0);
    } else {
      throw new Error(`unknown option: ${arg}`);
    }
  }

  if (!result.targetUrl) {
    throw new Error("--target-url is required");
  }

  return result;
}

async function loadPlaywright() {
  try {
    return await import("playwright");
  } catch (error) {
    throw new Error(
      [
        "playwright dependency is missing.",
        "Install it in the project or in a dedicated regression runner package before using windows-browser-regression.mjs.",
        "Example: npm install -D playwright",
      ].join(" "),
      { cause: error },
    );
  }
}

async function loadScript(scriptPath) {
  const absolutePath = path.resolve(scriptPath);
  if (!fs.existsSync(absolutePath)) {
    throw new Error(`script not found: ${absolutePath}`);
  }

  const mod = await import(pathToFileURL(absolutePath).href);
  const fn = mod.default || mod.run;
  if (typeof fn !== "function") {
    throw new Error(`script must export default async function or named run(): ${absolutePath}`);
  }

  return { absolutePath, fn };
}

async function fetchVersion(cdpOrigin) {
  const url = `${cdpOrigin.replace(/\/$/, "")}/json/version`;
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`CDP version endpoint failed: ${response.status} ${response.statusText}`);
  }

  return response.json();
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const { chromium } = await loadPlaywright();
  const version = await fetchVersion(args.cdpOrigin);
  const wsEndpoint = version.webSocketDebuggerUrl;

  if (!wsEndpoint) {
    throw new Error("webSocketDebuggerUrl is missing from /json/version");
  }

  const browser = await chromium.connectOverCDP(wsEndpoint);
  try {
    const context = browser.contexts()[0] || (await browser.newContext());
    const page = context.pages()[0] || (await context.newPage());

    await page.goto(args.targetUrl, {
      timeout: args.timeoutMs,
      waitUntil: "domcontentloaded",
    });

    if (args.script) {
      const { absolutePath, fn } = await loadScript(args.script);
      const result = await fn({ browser, context, page, chromium });
      console.log(
        JSON.stringify(
          {
            browser: version.Browser,
            mode: "script",
            script: absolutePath,
            result: result ?? null,
            targetUrl: args.targetUrl,
          },
          null,
          2,
        ),
      );
      return;
    }

    console.log(
      JSON.stringify(
        {
          browser: version.Browser,
          mode: "default",
          targetUrl: args.targetUrl,
          title: await page.title(),
          url: page.url(),
        },
        null,
        2,
      ),
    );
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  console.error(`windows-browser-regression: ${error.message}`);
  process.exit(1);
});
