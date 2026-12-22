#!/usr/bin/env node

const fs = require("fs");

if (process.argv.length !== 7) {
  console.error("Usage: node ys12_ppsspp_event_trace.js <port> <load-base> <output-jsonl> <timeout-seconds> <max-hits>");
  process.exit(2);
}

const port = Number(process.argv[2]);
const loadBase = Number(process.argv[3]);
const output = process.argv[4];
const timeoutSeconds = Number(process.argv[5]);
const maxHits = Number(process.argv[6]);
if (![port, loadBase, timeoutSeconds, maxHits].every(Number.isInteger) || port <= 0 || timeoutSeconds <= 0 || maxHits <= 0) {
  throw new Error("Invalid numeric argument");
}

const staticAddresses = {
  contextCreate: 0xA628C,
  contextRestore: 0xA6380,
  dialogue: 0xA6C50,
  conditionalDialogue: 0xA72EC,
};
const addresses = Object.fromEntries(Object.entries(staticAddresses).map(([key, value]) => [key, loadBase + value]));
const type5Global = loadBase + 0x2754FC;
const currentContextGlobal = loadBase + 0x458BBC;
const breakpointAddresses = Object.values(addresses);
const socket = new WebSocket(`ws://127.0.0.1:${port}/debugger`, "debugger.ppsspp.org");

let finished = false;
let ready = 0;
let hitCount = 0;
let collecting = false;
let current = null;
let pendingReads = [];

function record(value) {
  fs.appendFileSync(output, JSON.stringify({ time: new Date().toISOString(), ...value }) + "\n");
}

function send(event, values = {}) {
  socket.send(JSON.stringify({ event, ...values }));
}

function readMemory(label, address, size) {
  pendingReads.push({ label, address, size });
  if (pendingReads.length === 1) send("memory.read", { address, size });
}

function resume() {
  collecting = false;
  current = null;
  pendingReads = [];
  send("cpu.resume");
}

function cleanupAndFinish(code, message) {
  if (finished) return;
  finished = true;
  clearTimeout(timer);
  for (const address of breakpointAddresses) send("cpu.breakpoint.remove", { address });
  try { send("cpu.resume"); } catch (_) {}
  record({ kind: "trace_finish", code, message, hitCount });
  if (message) console.log(message);
  setTimeout(() => {
    try { socket.close(); } catch (_) {}
    process.exitCode = code;
  }, 250);
}

const timer = setTimeout(() => cleanupAndFinish(3, "TRACE_TIMEOUT"), timeoutSeconds * 1000);

socket.onopen = () => {
  fs.writeFileSync(output, "");
  record({ kind: "trace_start", port, loadBase, addresses, type5Global, currentContextGlobal });
  for (const address of breakpointAddresses) {
    send("cpu.breakpoint.add", { address, enabled: true });
  }
};

socket.onerror = () => cleanupAndFinish(1, "TRACE_CONNECTION_ERROR");
socket.onclose = () => {
  if (!finished) cleanupAndFinish(1, "TRACE_CONNECTION_CLOSED");
};

socket.onmessage = (message) => {
  if (finished) return;
  let data;
  try { data = JSON.parse(message.data); } catch (_) { return; }
  if (data.event === "error") {
    record({ kind: "debugger_error", response: data });
    cleanupAndFinish(1, `TRACE_ERROR ${data.message || "unknown"}`);
    return;
  }
  if (data.event === "cpu.breakpoint.add") {
    ready += 1;
    if (ready === breakpointAddresses.length) {
      console.log(`TRACE_READY port=${port} base=0x${loadBase.toString(16)}`);
      record({ kind: "trace_ready", breakpointCount: ready });
    }
    return;
  }
  if (data.event === "cpu.stepping" && ready === breakpointAddresses.length && !collecting) {
    collecting = true;
    current = { kind: "breakpoint_hit", stepping: data, memories: {} };
    send("cpu.getAllRegs");
    return;
  }
  if (data.event === "cpu.getAllRegs" && collecting && current) {
    const gpr = Array.isArray(data.categories) ? data.categories.find((category) => category.name === "GPR") : null;
    if (!gpr) return cleanupAndFinish(1, "TRACE_NO_GPR");
    current.registers = Object.fromEntries(gpr.registerNames.map((name, index) => [name, gpr.uintValues[index]]));
    current.pc = Number(current.registers.pc);
    current.staticPc = current.pc - loadBase;
    current.hit = Object.keys(addresses).find((key) => addresses[key] === current.pc) || "unknown";
    readMemory("type5_global", type5Global, 4);
    readMemory("current_context_global", currentContextGlobal, 4);
    readMemory("code", current.pc, 32);
    if (current.hit === "contextRestore") readMemory("restore_header", Number(current.registers.a0), 0x20);
    return;
  }
  if (data.event === "memory.read" && collecting && current && pendingReads.length) {
    const request = pendingReads[0];
    current.memories[request.label] = { address: request.address, size: request.size, base64: data.base64 || null };
    pendingReads.shift();
    if (pendingReads.length) {
      const next = pendingReads[0];
      send("memory.read", { address: next.address, size: next.size });
      return;
    }
    const contextPointerData = current.memories.current_context_global;
    if (contextPointerData && !current.contextRequested && typeof contextPointerData.base64 === "string") {
      const bytes = Buffer.from(contextPointerData.base64, "base64");
      const pointer = bytes.length >= 4 ? bytes.readUInt32LE(0) : 0;
      current.currentContextPointer = pointer;
      current.contextRequested = true;
      if (pointer >= 0x08000000 && pointer < 0x0C000000) {
        readMemory("current_context", pointer, 32);
        return;
      }
    }
    if ((current.hit === "dialogue" || current.hit === "conditionalDialogue") && current.memories.current_context && !current.bytecodeRequested) {
      const bytes = Buffer.from(current.memories.current_context.base64 || "", "base64");
      if (bytes.length >= 12) {
        const script = bytes.readUInt32LE(4);
        const cursor = bytes.readUInt32LE(8);
        current.type8Index = bytes.readUInt32LE(0);
        current.scriptPointer = script;
        current.scriptCursor = cursor;
        current.bytecodeRequested = true;
        if (script >= 0x08000000 && script < 0x0C000000 && cursor < 0x100000) {
          readMemory("dialogue_operands", script + cursor, 8);
          return;
        }
      }
    }
    hitCount += 1;
    record(current);
    console.log(`TRACE_HIT ${current.hit} pc=0x${current.pc.toString(16)} count=${hitCount}`);
    if (current.hit === "dialogue" || current.hit === "conditionalDialogue" || hitCount >= maxHits) cleanupAndFinish(0, `TRACE_SAVED ${output}`);
    else resume();
  }
};
