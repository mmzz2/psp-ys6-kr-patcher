#!/usr/bin/env node

const fs = require("fs");

if (process.argv.length !== 8) {
  console.error("Usage: node ys12_ppsspp_type8_activation_trace.js <port> <load-base> <output-jsonl> <timeout-seconds> <max-matches> <type8-csv>");
  process.exit(2);
}

const port = Number(process.argv[2]);
const loadBase = Number(process.argv[3]);
const output = process.argv[4];
const timeoutSeconds = Number(process.argv[5]);
const maxMatches = Number(process.argv[6]);
const interests = new Set(process.argv[7].split(",").map(Number));
if (![port, loadBase, timeoutSeconds, maxMatches, ...interests].every(Number.isInteger) || port <= 0 || timeoutSeconds <= 0 || maxMatches <= 0) {
  throw new Error("Invalid numeric argument");
}

const points = {
  ensureContext: loadBase + 0xA633C,
  allocateContext: loadBase + 0xA628C,
};
const breakpoints = Object.values(points);
const type5Global = loadBase + 0x2754FC;
const currentContextGlobal = loadBase + 0x458BBC;
const socket = new WebSocket(`ws://127.0.0.1:${port}/debugger`, "debugger.ppsspp.org");

let finished = false;
let ready = 0;
let collecting = false;
let current = null;
let reads = [];
let matchCount = 0;
let ignoredCount = 0;

function record(value) {
  fs.appendFileSync(output, JSON.stringify({ time: new Date().toISOString(), ...value }) + "\n");
}
function send(event, values = {}) { socket.send(JSON.stringify({ event, ...values })); }
function readablePointer(value) { return Number.isInteger(value) && value >= 0x08000000 && value < 0x0C000000; }
function queueRead(label, address, size) { reads.push({ label, address, size }); }
function runNextRead() {
  if (!reads.length) return finishMatch();
  const next = reads[0];
  send("memory.read", { address: next.address, size: next.size });
}
function resume() {
  collecting = false;
  current = null;
  reads = [];
  send("cpu.resume");
}
function cleanupAndFinish(code, message) {
  if (finished) return;
  finished = true;
  clearTimeout(timer);
  for (const address of breakpoints) send("cpu.breakpoint.remove", { address });
  try { send("cpu.resume"); } catch (_) {}
  record({ kind: "trace_finish", code, message, matchCount, ignoredCount });
  console.log(message);
  setTimeout(() => {
    try { socket.close(); } catch (_) {}
    process.exitCode = code;
  }, 250);
}
function finishMatch() {
  matchCount += 1;
  record(current);
  console.log(`ACTIVATION_MATCH point=${current.point} type8=${current.type8Index} count=${matchCount}`);
  if (matchCount >= maxMatches) cleanupAndFinish(0, `ACTIVATION_TRACE_SAVED ${output}`);
  else resume();
}

const timer = setTimeout(() => cleanupAndFinish(3, "ACTIVATION_TRACE_TIMEOUT"), timeoutSeconds * 1000);

socket.onopen = () => {
  fs.writeFileSync(output, "");
  record({ kind: "trace_start", port, loadBase, points, interests: [...interests], type5Global, currentContextGlobal });
  for (const address of breakpoints) send("cpu.breakpoint.add", { address, enabled: true });
};
socket.onerror = () => cleanupAndFinish(1, "ACTIVATION_TRACE_CONNECTION_ERROR");
socket.onclose = () => { if (!finished) cleanupAndFinish(1, "ACTIVATION_TRACE_CONNECTION_CLOSED"); };

socket.onmessage = (message) => {
  if (finished) return;
  let data;
  try { data = JSON.parse(message.data); } catch (_) { return; }
  if (data.event === "error") {
    record({ kind: "debugger_error", response: data });
    return cleanupAndFinish(1, `ACTIVATION_TRACE_ERROR ${data.message || "unknown"}`);
  }
  if (data.event === "cpu.breakpoint.add") {
    ready += 1;
    if (ready === breakpoints.length) {
      record({ kind: "trace_ready", breakpointCount: ready });
      console.log(`ACTIVATION_TRACE_READY interests=${[...interests].join(",")}`);
    }
    return;
  }
  if (data.event === "cpu.stepping" && ready === breakpoints.length && !collecting) {
    collecting = true;
    current = { kind: "activation_hit", stepping: data, memories: {} };
    send("cpu.getAllRegs");
    return;
  }
  if (data.event === "cpu.getAllRegs" && collecting && current) {
    const gpr = Array.isArray(data.categories) ? data.categories.find((category) => category.name === "GPR") : null;
    if (!gpr) return cleanupAndFinish(1, "ACTIVATION_TRACE_NO_GPR");
    current.registers = Object.fromEntries(gpr.registerNames.map((name, index) => [name, gpr.uintValues[index]]));
    current.pc = Number(current.registers.pc);
    current.staticPc = current.pc - loadBase;
    current.point = Object.keys(points).find((key) => points[key] === current.pc) || "unknown";
    current.type8Index = Number(current.registers.a0);
    if (!interests.has(current.type8Index)) {
      ignoredCount += 1;
      return resume();
    }
    queueRead("type5_global", type5Global, 4);
    queueRead("current_context_global", currentContextGlobal, 4);
    if (readablePointer(current.registers.sp)) queueRead("stack", current.registers.sp, 0x180);
    const names = ["a1", "a2", "a3", "v0", "v1", "s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7", "fp", "ra"];
    const seen = new Set();
    current.pointerRegisters = {};
    for (const name of names) {
      const value = Number(current.registers[name]);
      if (!readablePointer(value) || seen.has(value)) continue;
      seen.add(value);
      current.pointerRegisters[name] = value;
      queueRead(`reg_${name}`, value, 0x100);
    }
    runNextRead();
    return;
  }
  if (data.event === "memory.read" && collecting && current && reads.length) {
    const request = reads.shift();
    current.memories[request.label] = { address: request.address, size: request.size, base64: data.base64 || null };
    runNextRead();
  }
};

