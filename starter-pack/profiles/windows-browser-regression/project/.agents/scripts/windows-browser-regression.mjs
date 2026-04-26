import fs from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { pathToFileURL } from "node:url";

function usage() {
  console.error(`Usage:
  node .agents/scripts/windows-browser-regression.mjs --target-url <url> [--script <file>] [--cdp-origin <origin>] [--timeout-ms <ms>]

Options:
  --target-url <url>           需要打开的目标地址。必填。
  --script <file>              可选。导出 default 或 run() 的 ESM 脚本。
  --cdp-origin <url>           CDP HTTP 入口。默认 http://127.0.0.1:9222
  --playwright-dir <dir>       可选。项目根或单独 regression runner 包目录，用于解析 playwright。
  --timeout-ms <ms>            导航超时。默认 30000。
  --settle-ms <ms>             导航后等待诊断事件的时间。默认 1000。
  --screenshot <file>          可选。显式写入截图文件；默认不写产物。
  --fail-on-console-error      如果捕获 console error，则退出非零。
  --fail-on-request-failure    如果捕获 request failure，则退出非零。
  --fail-on-http-error         如果捕获 5xx HTTP response，则退出非零。
`);
}

function parseArgs(argv) {
  const result = {
    cdpOrigin: "http://127.0.0.1:9222",
    playwrightDir: process.env.PLAYWRIGHT_DIR || "",
    failOnConsoleError: false,
    failOnHttpError: false,
    failOnRequestFailure: false,
    screenshot: "",
    settleMs: 1000,
    timeoutMs: 30000,
    script: "",
    targetUrl: "",
  };

  function readValue(index, name) {
    const value = argv[index + 1] || "";
    if (!value || value.startsWith("--")) {
      throw new Error(`${name} requires a value`);
    }
    return value;
  }

  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--target-url") {
      result.targetUrl = readValue(i, "--target-url");
      i += 1;
    } else if (arg === "--script") {
      result.script = readValue(i, "--script");
      i += 1;
    } else if (arg === "--cdp-origin") {
      result.cdpOrigin = readValue(i, "--cdp-origin");
      i += 1;
    } else if (arg === "--playwright-dir") {
      result.playwrightDir = readValue(i, "--playwright-dir");
      i += 1;
    } else if (arg === "--timeout-ms") {
      result.timeoutMs = Number(readValue(i, "--timeout-ms"));
      i += 1;
    } else if (arg === "--settle-ms") {
      result.settleMs = Number(readValue(i, "--settle-ms"));
      i += 1;
    } else if (arg === "--screenshot") {
      result.screenshot = readValue(i, "--screenshot");
      i += 1;
    } else if (arg === "--fail-on-console-error") {
      result.failOnConsoleError = true;
    } else if (arg === "--fail-on-request-failure") {
      result.failOnRequestFailure = true;
    } else if (arg === "--fail-on-http-error") {
      result.failOnHttpError = true;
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

  if (!Number.isFinite(result.timeoutMs) || result.timeoutMs <= 0) {
    throw new Error("--timeout-ms must be a positive number");
  }

  if (!Number.isFinite(result.settleMs) || result.settleMs < 0) {
    throw new Error("--settle-ms must be a non-negative number");
  }

  return result;
}

function requirePlaywrightFrom(playwrightDir) {
  const absoluteDir = path.resolve(playwrightDir);
  const bases = [absoluteDir];

  if (path.basename(absoluteDir) === "playwright") {
    bases.push(path.dirname(path.dirname(absoluteDir)));
  }

  let lastError;
  for (const base of bases) {
    try {
      const requireFromBase = createRequire(path.join(base, "package.json"));
      return requireFromBase("playwright");
    } catch (error) {
      lastError = error;
    }
  }

  throw lastError;
}

async function loadPlaywright(playwrightDir) {
  if (playwrightDir) {
    try {
      return requirePlaywrightFrom(playwrightDir);
    } catch (error) {
      throw new Error(
        [
          "playwright dependency is missing.",
          `Could not resolve playwright from --playwright-dir: ${path.resolve(playwrightDir)}.`,
          "Install it in that directory or pass a valid dedicated regression runner package directory.",
        ].join(" "),
        { cause: error },
      );
    }
  }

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

function safeUrl(rawUrl) {
  try {
    const url = new URL(rawUrl);
    url.username = "";
    url.password = "";
    url.search = "";
    url.hash = "";
    return url.toString();
  } catch {
    return String(rawUrl).split("?")[0].split("#")[0];
  }
}

function pushLimited(items, item, limit = 50) {
  if (items.length < limit) {
    items.push(item);
  }
}

function attachDiagnostics(page) {
  const diagnostics = {
    consoleErrors: [],
    httpErrors: [],
    pageErrors: [],
    requestFailures: [],
  };

  page.on("console", (message) => {
    if (message.type() !== "error") {
      return;
    }

    pushLimited(diagnostics.consoleErrors, {
      text: message.text(),
      type: message.type(),
    });
  });

  page.on("pageerror", (error) => {
    pushLimited(diagnostics.pageErrors, {
      message: error.message,
    });
  });

  page.on("requestfailed", (request) => {
    pushLimited(diagnostics.requestFailures, {
      errorText: request.failure()?.errorText || "unknown",
      method: request.method(),
      url: safeUrl(request.url()),
    });
  });

  page.on("response", (response) => {
    const status = response.status();
    if (status < 500) {
      return;
    }

    pushLimited(diagnostics.httpErrors, {
      method: response.request().method(),
      status,
      statusText: response.statusText(),
      url: safeUrl(response.url()),
    });
  });

  return diagnostics;
}

async function maybeWriteScreenshot(page, screenshotPath) {
  if (!screenshotPath) {
    return null;
  }

  const absolutePath = path.resolve(screenshotPath);
  fs.mkdirSync(path.dirname(absolutePath), { recursive: true });
  await page.screenshot({ fullPage: true, path: absolutePath });
  return absolutePath;
}

function diagnosticsFailures(args, diagnostics) {
  const failures = [];

  if (args.failOnConsoleError && diagnostics.consoleErrors.length > 0) {
    failures.push(`consoleErrors=${diagnostics.consoleErrors.length}`);
  }

  if (args.failOnRequestFailure && diagnostics.requestFailures.length > 0) {
    failures.push(`requestFailures=${diagnostics.requestFailures.length}`);
  }

  if (args.failOnHttpError && diagnostics.httpErrors.length > 0) {
    failures.push(`httpErrors=${diagnostics.httpErrors.length}`);
  }

  return failures;
}

function printResult(result, strictFailures) {
  console.log(
    JSON.stringify(
      {
        ...result,
        strictFailures,
      },
      null,
      2,
    ),
  );
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const { chromium } = await loadPlaywright(args.playwrightDir);
  const version = await fetchVersion(args.cdpOrigin);
  const wsEndpoint = version.webSocketDebuggerUrl;

  if (!wsEndpoint) {
    throw new Error("webSocketDebuggerUrl is missing from /json/version");
  }

  const browser = await chromium.connectOverCDP(wsEndpoint);
  try {
    const context = browser.contexts()[0] || (await browser.newContext());
    const page = context.pages()[0] || (await context.newPage());
    const diagnostics = attachDiagnostics(page);

    await page.goto(args.targetUrl, {
      timeout: args.timeoutMs,
      waitUntil: "domcontentloaded",
    });

    if (args.settleMs > 0) {
      await page.waitForTimeout(args.settleMs);
    }

    if (args.script) {
      const { absolutePath, fn } = await loadScript(args.script);
      const result = await fn({ browser, chromium, context, diagnostics, page });
      const screenshot = await maybeWriteScreenshot(page, args.screenshot);
      const strictFailures = diagnosticsFailures(args, diagnostics);
      printResult(
        {
          browser: version.Browser,
          diagnostics,
          mode: "script",
          result: result ?? null,
          screenshot,
          script: absolutePath,
          targetUrl: args.targetUrl,
          title: await page.title(),
          url: page.url(),
        },
        strictFailures,
      );
      if (strictFailures.length > 0) {
        throw new Error(`strict diagnostics failed: ${strictFailures.join(", ")}`);
      }
      return;
    }

    const screenshot = await maybeWriteScreenshot(page, args.screenshot);
    const strictFailures = diagnosticsFailures(args, diagnostics);
    printResult(
      {
        browser: version.Browser,
        diagnostics,
        mode: "default",
        screenshot,
        targetUrl: args.targetUrl,
        title: await page.title(),
        url: page.url(),
      },
      strictFailures,
    );
    if (strictFailures.length > 0) {
      throw new Error(`strict diagnostics failed: ${strictFailures.join(", ")}`);
    }
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  console.error(`windows-browser-regression: ${error.message}`);
  process.exit(1);
});
