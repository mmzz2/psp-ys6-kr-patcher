#!/usr/bin/env node

const fs = require("fs");

if (process.argv.length !== 7) {
  console.error("Usage: node ys12_ppsspp_npc_attribution_trace.js <port> <load-base> <output-jsonl> <timeout-seconds> <max-dialogues>");
  process.exit(2);
}

const port = Number(process.argv[2]);
const loadBase = Number(process.argv[3]);
const output = process.argv[4];
const timeoutSeconds = Number(process.argv[5]);
const maxDialogues = Number(process.argv[6]);
if (![port, loadBase, timeoutSeconds, maxDialogues].every(Number.isInteger) || port <= 0 || timeoutSeconds <= 0 || maxDialogues <= 0) {
  throw new Error("Invalid numeric argument");
}

const handlers = {
  dialogue: loadBase + 0xA6C50,
  conditionalDialogue: loadBase + 0xA72EC,
};
const breakpointAddresses = Object.values(handlers);
const type5Global = loadBase + 0x2754FC;
const currentContextGlobal = loadBase + 0x458BBC;
const socket = new WebSocket(`ws://127.0.0.1:${port}/debugger`, "debugger.ppsspp.org");

let finished = false;
let ready = 0;
let hitCount = 0;
let collecting = false;
let current = null;
let reads = [];

function record(value) {
  fs.appendFileSync(output, JSON.stringify({ time: new Date().toISOString(), ...value }) + "\n");
}

function send(event, values = {}) {
  socket.send(JSON.stringify({ event, ...values }));
}

function readablePointer(value) {
  return Number.isInteger(value) && value >= 0x08000000 && value < 0x0C000000;
}

function queueRead(label, address, size) {
  reads.push({ label, address, size });
}

function runNextRead() {
  if (!reads.length) return finishHit();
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
  for (const address of breakpointAddresses) send("cpu.breakpoint.remove", { address });
  try { send("cpu.resume"); } catch (_) {}
  record({ kind: "trace_finish", code, message, hitCount });
  if (message) console.log(message);
  setTimeout(() => {
    try { socket.close(); } catch (_) {}
    process.exitCode = code;
  }, 250);
}

function finishHit() {
  hitCount += 1;
  record(current);
  console.log(`NPC_TRACE_HIT ${current.hit} count=${hitCount} type8=${current.type8Index ?? "?"}`);
  if (hitCount >= maxDialogues) cleanupAndFinish(0, `NPC_TRACE_SAVED ${output}`);
  else resume();
}

const timer = setTimeout(() => cleanupAndFinish(3, "NPC_TRACE_TIMEOUT"), timeoutSeconds * 1000);

socket.onopen = () => {
  fs.writeFileSync(output, "");
  record({ kind: "trace_start", port, loadBase, handlers, type5Global, currentContextGlobal });
  for (const address of breakpointAddresses) send("cpu.breakpoint.add", { address, enabled: true });
};

socket.onerror = () => cleanupAndFinish(1, "NPC_TRACE_CONNECTION_ERROR");
socket.onclose = () => {
  if (!finished) cleanupAndFinish(1, "NPC_TRACE_CONNECTION_CLOSED");
};

socket.onmessage = (message) => {
  if (finished) return;
  let data;
  try { data = JSON.parse(message.data); } catch (_) { return; }
  if (data.event === "error") {
    record({ kind: "debugger_error", response: data });
    cleanupAndFinish(1, `NPC_TRACE_ERROR ${data.message || "unknown"}`);
    return;
  }
  if (data.event === "cpu.breakpoint.add") {
    ready += 1;
    if (ready === breakpointAddresses.length) {
      record({ kind: "trace_ready", breakpointCount: ready });
      console.log(`NPC_TRACE_READY port=${port} base=0x${loadBase.toString(16)}`);
    }
    return;
  }
  if (data.event === "cpu.stepping" && ready === breakpointAddresses.length && !collecting) {
    collecting = true;
    current = { kind: "dialogue_hit", stepping: data, memories: {} };
    send("cpu.getAllRegs");
    return;
  }
  if (data.event === "cpu.getAllRegs" && collecting && current) {
    const gpr = Array.isArray(data.categories) ? data.categories.find((category) => category.name === "GPR") : null;
    if (!gpr) return cleanupAndFinish(1, "NPC_TRACE_NO_GPR");
    current.registers = Object.fromEntries(gpr.registerNames.map((name, index) => [name, gpr.uintValues[index]]));
    current.pc = Number(current.registers.pc);
    current.staticPc = current.pc - loadBase;
    current.hit = Object.keys(handlers).find((key) => handlers[key] === current.pc) || "unknown";
    queueRead("type5_global", type5Global, 4);
    queueRead("current_context_global", currentContextGlobal, 4);
    if (readablePointer(current.registers.sp)) queueRead("stack", current.registers.sp, 0x100);
    const pointerRegisters = ["a0", "a1", "a2", "a3", "s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7", "fp", "ra"];
    current.pointerRegisters = {};
    const seen = new Set();
    for (const name of pointerRegisters) {
      const value = Number(current.registers[name]);
      if (!readablePointer(value) || seen.has(value)) continue;
      seen.add(value);
      current.pointerRegisters[name] = value;
      queueRead(`reg_${name}`, value, 0x80);
    }
    runNextRead();
    return;
  }
  if (data.event === "memory.read" && collecting && current && reads.length) {
    const request = reads.shift();
    current.memories[request.label] = { address: request.address, size: request.size, base64: data.base64 || null };
    if (request.label === "current_context_global" && typeof data.base64 === "string") {
      const bytes = Buffer.from(data.base64, "base64");
      const pointer = bytes.length >= 4 ? bytes.readUInt32LE(0) : 0;
      current.currentContextPointer = pointer;
      if (readablePointer(pointer)) queueRead("current_context", pointer, 0x80);
    }
    if (request.label === "current_context" && typeof data.base64 === "string") {
      const bytes = Buffer.from(data.base64, "base64");
      if (bytes.length >= 12) {
        current.type8Index = bytes.readUInt32LE(0);
        current.scriptPointer = bytes.readUInt32LE(4);
        current.scriptCursor = bytes.readUInt32LE(8);
        const operandAddress = current.scriptPointer + current.scriptCursor;
        if (readablePointer(operandAddress)) queueRead("dialogue_operands", operandAddress, 8);
      }
    }
    runNextRead();
  }
};

