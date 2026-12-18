#!/usr/bin/env python3
"""OpenRouter API runner and zero-cost local input prompt logger.

Uses Python standard library only (0 external packages).
"""

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import sys
import urllib.error
import urllib.request

defaultBaseUrl = "https://openrouter.ai/api/v1"
defaultWorkerModel = "deepseek/deepseek-v4.1-flash"
defaultOrchestratorModel = "moonshotai/kimi-k3.1-pro"
defaultPromptLogPath = ".openrouter-logs/prompts.log"
defaultMaxTokens = 2048
defaultOrchestratorSystemPrompt = (
    "Write a concise, actionable implementation plan and technical spec. "
    "Use short bullet points only and omit filler."
)


def configureStdioEncoding():
    """Ensure UTF-8 stdout/stderr on Windows consoles when supported."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def getRepoRoot():
    """Resolve repository root from develop/openrouter/openrouterRunner.py."""
    return Path(__file__).resolve().parents[2]


def loadEnvFile(envFilePath):
    """Load key=value pairs from .env without overriding existing process env vars."""
    if not envFilePath.is_file():
        return []

    loadedKeys = []
    with envFilePath.open("r", encoding="utf-8") as envHandle:
        for rawLine in envHandle:
            strippedLine = rawLine.strip()
            if not strippedLine or strippedLine.startswith("#"):
                continue
            if strippedLine.startswith("export "):
                strippedLine = strippedLine[7:].strip()
            if "=" not in strippedLine:
                continue

            envKey, envValue = strippedLine.split("=", 1)
            envKey = envKey.strip()
            envValue = envValue.strip()

            if not envKey:
                continue
            if len(envValue) >= 2 and (
                (envValue[0] == '"' and envValue[-1] == '"')
                or (envValue[0] == "'" and envValue[-1] == "'")
            ):
                envValue = envValue[1:-1]

            if envKey not in os.environ:
                os.environ[envKey] = envValue
                loadedKeys.append(envKey)

    return loadedKeys


def resolveLogFilePath(repoRoot, cliLogPath):
    """Resolve prompt log path from CLI override or OPENROUTER_PROMPT_LOG_PATH."""
    if cliLogPath:
        return Path(cliLogPath)

    configuredPath = os.environ.get("OPENROUTER_PROMPT_LOG_PATH", "").strip()
    if not configuredPath:
        configuredPath = defaultPromptLogPath

    candidatePath = Path(configuredPath)
    if candidatePath.is_absolute():
        return candidatePath
    return repoRoot / candidatePath


def appendPromptLog(logFilePath, modelId, roleName, inputPrompt):
    """Append a 1-line header and input prompt to the local UTF-8 log file.

    Zero extra API calls. Never logs response bodies or API keys.
    """
    logFilePath.parent.mkdir(parents=True, exist_ok=True)
    timestampText = datetime.now().astimezone().isoformat(timespec="seconds")
    headerLine = f"[{timestampText}] model={modelId} role={roleName}"
    cleanPrompt = inputPrompt.rstrip("\r\n")
    entryText = f"{headerLine}\n{cleanPrompt}\n\n"

    with logFilePath.open("a", encoding="utf-8") as logHandle:
        logHandle.write(entryText)


def buildPayload(modelId, userPrompt, systemPrompt, maxTokens):
    """Build standard OpenRouter Chat Completions JSON payload."""
    messagesList = []
    if systemPrompt:
        messagesList.append({"role": "system", "content": systemPrompt})
    messagesList.append({"role": "user", "content": userPrompt})

    return {
        "model": modelId,
        "messages": messagesList,
        "max_tokens": maxTokens,
    }


def extractContentText(responseData):
    """Extract assistant message text from an OpenRouter Chat Completions response."""
    choicesList = responseData.get("choices")
    if not isinstance(choicesList, list) or not choicesList:
        raise ValueError("OpenRouter response did not include any choices.")

    messageObj = choicesList[0].get("message", {})
    contentValue = messageObj.get("content", "")
    if isinstance(contentValue, str):
        return contentValue
    if isinstance(contentValue, list):
        textParts = []
        for partItem in contentValue:
            if isinstance(partItem, dict) and partItem.get("type") == "text":
                textParts.append(str(partItem.get("text", "")))
        return "".join(textParts)
    return str(contentValue)


def formatUsdAmount(amountValue):
    """Format a numeric USD value cleanly, or return 'n/a' when absent."""
    if isinstance(amountValue, bool) or not isinstance(amountValue, (int, float)):
        return "n/a"
    numericValue = float(amountValue)
    if 0 < abs(numericValue) < 1e-6:
        return f"${numericValue:.8f}"
    return f"${numericValue:.6f}"


def formatTokenCount(tokenValue):
    """Format an integer token count, or return 'n/a' when absent."""
    if isinstance(tokenValue, bool) or not isinstance(tokenValue, (int, float)):
        return "n/a"
    return str(int(tokenValue))


def formatUsageLine(roleName, modelId, usageObj):
    """Build a single-line stderr usage summary from Chat Completions usage data."""
    usageDict = usageObj if isinstance(usageObj, dict) else {}
    promptText = formatTokenCount(usageDict.get("prompt_tokens"))
    completionText = formatTokenCount(usageDict.get("completion_tokens"))
    totalText = formatTokenCount(usageDict.get("total_tokens"))
    costText = formatUsdAmount(usageDict.get("cost"))
    return (
        f"[usage] role={roleName} model={modelId} "
        f"prompt={promptText} completion={completionText} "
        f"total={totalText} cost={costText}"
    )


def sendOpenRouterRequest(endpointUrl, apiKey, methodName, payload=None):
    """Send an HTTP JSON request to OpenRouter and return parsed JSON."""
    requestHeaders = {
        "Authorization": f"Bearer {apiKey}",
        "X-Title": "2026-02-FARMing-thon-half50",
    }
    encodedBody = None
    if payload is not None:
        encodedBody = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        requestHeaders["Content-Type"] = "application/json"

    requestObj = urllib.request.Request(
        endpointUrl,
        data=encodedBody,
        headers=requestHeaders,
        method=methodName,
    )

    try:
        with urllib.request.urlopen(requestObj, timeout=120) as responseObj:
            rawBody = responseObj.read().decode("utf-8")
    except urllib.error.HTTPError as httpErr:
        errorDetail = ""
        try:
            errorDetail = httpErr.read().decode("utf-8", errors="replace").strip()
        except Exception:
            errorDetail = ""
        if errorDetail:
            raise RuntimeError(
                f"OpenRouter HTTP {httpErr.code} error: {errorDetail}"
            ) from httpErr
        raise RuntimeError(f"OpenRouter HTTP {httpErr.code} error.") from httpErr
    except urllib.error.URLError as urlErr:
        raise RuntimeError(f"OpenRouter network error: {urlErr.reason}") from urlErr

    return json.loads(rawBody)


def callOpenRouter(baseUrl, apiKey, payload, roleName="worker"):
    """Send a Chat Completions request, log usage to stderr, and return text."""
    endpointUrl = f"{baseUrl.rstrip('/')}/chat/completions"
    responseData = sendOpenRouterRequest(
        endpointUrl,
        apiKey,
        "POST",
        payload=payload,
    )
    reportedModel = responseData.get("model") or payload.get("model", "")
    usageLine = formatUsageLine(roleName, reportedModel, responseData.get("usage"))
    print(usageLine, file=sys.stderr)
    return extractContentText(responseData)


def fetchKeyUsage(baseUrl, apiKey):
    """Fetch zero-token OpenRouter key usage and remaining budget metadata."""
    endpointUrl = f"{baseUrl.rstrip('/')}/key"
    responseData = sendOpenRouterRequest(endpointUrl, apiKey, "GET")
    keyData = responseData.get("data", responseData)
    if not isinstance(keyData, dict):
        raise ValueError("OpenRouter key usage response had an unexpected format.")
    return keyData


def formatKeyUsageReport(keyData):
    """Format OpenRouter /key metadata in USD without exposing secrets."""
    keyNameValue = keyData.get("name")
    keyNameText = (
        str(keyNameValue).strip()
        if isinstance(keyNameValue, str) and keyNameValue.strip()
        else "n/a"
    )
    reportLines = [
        "OpenRouter Key Usage (USD)",
        f"name: {keyNameText}",
        f"usage: {formatUsdAmount(keyData.get('usage'))}",
        f"usage_daily: {formatUsdAmount(keyData.get('usage_daily'))}",
        f"usage_weekly: {formatUsdAmount(keyData.get('usage_weekly'))}",
        f"usage_monthly: {formatUsdAmount(keyData.get('usage_monthly'))}",
        f"limit: {formatUsdAmount(keyData.get('limit'))}",
        f"limit_remaining: {formatUsdAmount(keyData.get('limit_remaining'))}",
        f"effective_budget: {formatUsdAmount(keyData.get('effective_budget'))}",
    ]
    return "\n".join(reportLines)


def buildWorkerPromptWithPlan(originalPrompt, planText):
    """Combine orchestrator plan and original task for worker execution."""
    return (
        "Follow the implementation plan below to complete the original task.\n\n"
        f"## Implementation Plan\n{planText.strip()}\n\n"
        f"## Original Task\n{originalPrompt.strip()}"
    )


def runWorkerMode(runtimeConfig, userPrompt, systemPrompt, dryRun):
    """Run single-stage worker model call (or zero-cost dry-run)."""
    workerModel = runtimeConfig["workerModel"]
    workerPayload = buildPayload(
        workerModel,
        userPrompt,
        systemPrompt,
        runtimeConfig["maxTokens"],
    )
    appendPromptLog(
        runtimeConfig["logFilePath"],
        workerModel,
        "worker",
        userPrompt,
    )

    if dryRun:
        dryRunReport = {
            "dryRun": True,
            "mode": "worker",
            "baseUrl": runtimeConfig["baseUrl"],
            "apiKeyConfigured": bool(runtimeConfig["apiKey"]),
            "logFilePath": str(runtimeConfig["logFilePath"]),
            "stages": [
                {
                    "role": "worker",
                    "model": workerModel,
                    "payload": workerPayload,
                }
            ],
        }
        return json.dumps(dryRunReport, ensure_ascii=False, indent=2)

    return callOpenRouter(
        runtimeConfig["baseUrl"],
        runtimeConfig["apiKey"],
        workerPayload,
        roleName="worker",
    )


def runOrchestrateMode(runtimeConfig, userPrompt, systemPrompt, dryRun):
    """Run two-stage orchestrator -> worker flow (or zero-cost dry-run)."""
    orchestratorModel = runtimeConfig["orchestratorModel"]
    workerModel = runtimeConfig["workerModel"]

    orchestratorPayload = buildPayload(
        orchestratorModel,
        userPrompt,
        defaultOrchestratorSystemPrompt,
        runtimeConfig["maxTokens"],
    )
    appendPromptLog(
        runtimeConfig["logFilePath"],
        orchestratorModel,
        "orchestrator",
        userPrompt,
    )

    if dryRun:
        planText = "[DRY-RUN PLAN PLACEHOLDER]"
    else:
        planText = callOpenRouter(
            runtimeConfig["baseUrl"],
            runtimeConfig["apiKey"],
            orchestratorPayload,
            roleName="orchestrator",
        )

    workerPrompt = buildWorkerPromptWithPlan(userPrompt, planText)
    workerPayload = buildPayload(
        workerModel,
        workerPrompt,
        systemPrompt,
        runtimeConfig["maxTokens"],
    )
    appendPromptLog(
        runtimeConfig["logFilePath"],
        workerModel,
        "worker",
        workerPrompt,
    )

    if dryRun:
        dryRunReport = {
            "dryRun": True,
            "mode": "orchestrate",
            "baseUrl": runtimeConfig["baseUrl"],
            "apiKeyConfigured": bool(runtimeConfig["apiKey"]),
            "logFilePath": str(runtimeConfig["logFilePath"]),
            "stages": [
                {
                    "role": "orchestrator",
                    "model": orchestratorModel,
                    "payload": orchestratorPayload,
                },
                {
                    "role": "worker",
                    "model": workerModel,
                    "payload": workerPayload,
                },
            ],
        }
        return json.dumps(dryRunReport, ensure_ascii=False, indent=2)

    return callOpenRouter(
        runtimeConfig["baseUrl"],
        runtimeConfig["apiKey"],
        workerPayload,
        roleName="worker",
    )


def parseArgs(argv=None):
    """Parse command-line arguments."""
    argParser = argparse.ArgumentParser(
        description=(
            "Run OpenRouter API calls in worker or orchestrate mode with "
            "zero-cost local input prompt logging."
        )
    )
    argParser.add_argument(
        "--mode",
        choices=["worker", "orchestrate"],
        default="worker",
        help="Execution mode: 'worker' (default) or 'orchestrate' (plan then implement).",
    )
    argParser.add_argument(
        "--prompt",
        default="",
        help="Inline prompt text.",
    )
    argParser.add_argument(
        "--prompt-file",
        dest="promptFile",
        default="",
        help="Path to a UTF-8 file containing the prompt.",
    )
    argParser.add_argument(
        "--system",
        default="",
        help="Optional system prompt for the worker stage.",
    )
    argParser.add_argument(
        "--model",
        default="",
        help="Single model override (overrides worker model).",
    )
    argParser.add_argument(
        "--max-tokens",
        dest="maxTokens",
        type=int,
        default=defaultMaxTokens,
        help=f"Maximum completion tokens per API call (default: {defaultMaxTokens}).",
    )
    argParser.add_argument(
        "--out",
        default="",
        help="Optional output file path to write the final result (UTF-8).",
    )
    argParser.add_argument(
        "--log-path",
        dest="logPath",
        default="",
        help="Override local input prompt log file path.",
    )
    argParser.add_argument(
        "--dry-run",
        dest="dryRun",
        action="store_true",
        help="Validate .env, model routing, payload, and local logger with 0 network calls.",
    )
    argParser.add_argument(
        "--check-usage",
        dest="checkUsage",
        action="store_true",
        help="Fetch zero-token OpenRouter key usage and remaining limit (USD) via GET /key.",
    )
    return argParser.parse_args(argv)


def readInputPrompt(parsedArgs):
    """Resolve user prompt from --prompt or --prompt-file."""
    hasInlinePrompt = bool(parsedArgs.prompt)
    hasPromptFile = bool(parsedArgs.promptFile)

    if hasInlinePrompt and hasPromptFile:
        raise ValueError("Specify either --prompt or --prompt-file, not both.")
    if not hasInlinePrompt and not hasPromptFile:
        raise ValueError("Either --prompt or --prompt-file is required.")

    if hasPromptFile:
        promptFilePath = Path(parsedArgs.promptFile)
        if not promptFilePath.is_file():
            raise ValueError(f"Prompt file not found: {promptFilePath}")
        promptText = promptFilePath.read_text(encoding="utf-8").strip()
    else:
        promptText = parsedArgs.prompt.strip()

    if not promptText:
        raise ValueError("Input prompt must not be empty.")
    return promptText


def writeOutputFile(outputPath, contentText):
    """Write result text to an output file using UTF-8 encoding."""
    targetPath = Path(outputPath)
    targetPath.parent.mkdir(parents=True, exist_ok=True)
    targetPath.write_text(contentText, encoding="utf-8")


def main(argv=None):
    """CLI entry point."""
    configureStdioEncoding()
    parsedArgs = parseArgs(argv)

    repoRoot = getRepoRoot()
    envFilePath = repoRoot / ".env"
    loadEnvFile(envFilePath)

    apiKey = os.environ.get("OPENROUTER_API_KEY", "").strip()
    baseUrl = os.environ.get("OPENROUTER_BASE_URL", "").strip() or defaultBaseUrl

    if parsedArgs.checkUsage:
        if not apiKey:
            print(
                "Error: OPENROUTER_API_KEY is empty. "
                "Set OPENROUTER_API_KEY in .env or process environment variables "
                "before checking key usage.",
                file=sys.stderr,
            )
            return 1
        try:
            keyData = fetchKeyUsage(baseUrl, apiKey)
            usageReportText = formatKeyUsageReport(keyData)
        except (RuntimeError, ValueError, OSError, json.JSONDecodeError) as usageErr:
            print(f"Error: {usageErr}", file=sys.stderr)
            return 1
        if parsedArgs.out:
            writeOutputFile(parsedArgs.out, usageReportText)
        print(usageReportText)
        return 0

    if parsedArgs.maxTokens <= 0:
        print("Error: --max-tokens must be a positive integer.", file=sys.stderr)
        return 2

    try:
        userPrompt = readInputPrompt(parsedArgs)
    except ValueError as inputErr:
        print(f"Error: {inputErr}", file=sys.stderr)
        return 2

    if not parsedArgs.dryRun and not apiKey:
        print(
            "Error: OPENROUTER_API_KEY is empty. "
            "Set OPENROUTER_API_KEY in .env or process environment variables "
            "before making live API calls (or pass --dry-run).",
            file=sys.stderr,
        )
        return 1

    envWorkerModel = (
        os.environ.get("OPENROUTER_WORKER_MODEL", "").strip() or defaultWorkerModel
    )
    envOrchestratorModel = (
        os.environ.get("OPENROUTER_ORCHESTRATOR_MODEL", "").strip()
        or defaultOrchestratorModel
    )
    workerModel = parsedArgs.model.strip() or envWorkerModel
    logFilePath = resolveLogFilePath(repoRoot, parsedArgs.logPath.strip())

    runtimeConfig = {
        "baseUrl": baseUrl,
        "apiKey": apiKey,
        "workerModel": workerModel,
        "orchestratorModel": envOrchestratorModel,
        "maxTokens": parsedArgs.maxTokens,
        "logFilePath": logFilePath,
    }

    try:
        if parsedArgs.mode == "orchestrate":
            resultText = runOrchestrateMode(
                runtimeConfig,
                userPrompt,
                parsedArgs.system.strip(),
                parsedArgs.dryRun,
            )
        else:
            resultText = runWorkerMode(
                runtimeConfig,
                userPrompt,
                parsedArgs.system.strip(),
                parsedArgs.dryRun,
            )
    except (RuntimeError, ValueError, OSError, json.JSONDecodeError) as runErr:
        print(f"Error: {runErr}", file=sys.stderr)
        return 1

    if parsedArgs.out:
        writeOutputFile(parsedArgs.out, resultText)

    print(resultText)
    return 0


if __name__ == "__main__":
    sys.exit(main())
