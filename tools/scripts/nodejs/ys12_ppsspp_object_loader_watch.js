#!/usr/bin/env node

const fs = require("fs");

if (process.argv.length !== 7) {
  console.error("Usage: node ys12_ppsspp_object_loader_watch.js <port> <address> <size> <output-jsonl> <timeout-seconds>");
  process.exit(2);
}
const port = Number(process.argv[2]);
const address = Number(process.argv[3]);
const size = Number(process.argv[4]);
const output = process.argv[5];
const timeoutSeconds = Number(process.argv[6]);
if (![port, address, size, timeoutSeconds].every(Number.isInteger) || port <= 0 || size <= 0 || timeoutSeconds <= 0) {
  throw new Error("Invalid numeric argument");
}

const socket = new WebSocket(`ws://127.0.0.1:${port}/debugger`, "debugger.ppsspp.org");
let ready = false;
let collecting = false;
let finished = false;
let hitCount = 0;
let current = null;
let pending = [];

function record(value) { fs.appendFileSync(output, JSON.stringify({ time: new Date().toISOString(), ...value }) + "\n"); }
function send(event, values = {}) { socket.send(JSON.stringify({ event, ...values })); }
function readablePointer(value) { return Number.isInteger(value) && value >= 0x08000000 && value < 0x0C000000; }
function queue(label, pointer, length) { pending.push({ label, address: pointer, size: length }); }
function nextRead() {
  if (!pending.length) return finishHit();
  send("memory.read", pending[0]);
}
function resume() {
  collecting = false;
  current = null;
  pending = [];
  send("cpu.resume");
}
function finishHit() {
  hitCount += 1;
  record(current);
  console.log(`OBJECT_WRITE_HIT count=${hitCount} pc=0x${Number(current.registers.pc).toString(16)}`);
  resume();
}
function finish(code, message) {
  if (finished) return;
  finished = true;
  clearTimeout(timer);
  try { send("memory.breakpoint.remove", { address, size }); } catch (_) {}
  try { send("cpu.resume"); } catch (_) {}
  record({ kind: "trace_finish", code, message, hitCount });
  console.log(message);
  setTimeout(() => {
    try { socket.close(); } catch (_) {}
    process.exitCode = code;
  }, 250);
}

const timer = setTimeout(() => finish(0, `OBJECT_WATCH_SAVED ${output}`), timeoutSeconds * 1000);
socket.onopen = () => {
  fs.writeFileSync(output, "");
  record({ kind: "trace_start", port, address, size });
  send("memory.breakpoint.add", { address, size, enabled: true, log: true, read: false, write: true, change: true,
    logFormat: "YS2 NPC object write pc={pc}" });
};
socket.onerror = () => finish(1, "OBJECT_WATCH_CONNECTION_ERROR");
socket.onclose = () => { if (!finished) finish(1, "OBJECT_WATCH_CONNECTION_CLOSED"); };
socket.onmessage = (message) => {
  if (finished) return;
  let data;
  try { data = JSON.parse(message.data); } catch (_) { return; }
  if (data.event === "error") {
    record({ kind: "debugger_error", response: data });
    return finish(1, `OBJECT_WATCH_ERROR ${data.message || "unknown"}`);
  }
  if (data.event === "memory.breakpoint.add") {
    ready = true;
    record({ kind: "trace_ready" });
    console.log(`OBJECT_WATCH_READY address=0x${address.toString(16)}`);
    return;
  }
  if (data.event === "cpu.stepping" && ready && !collecting) {
    collecting = true;
    current = { kind: "object_write_hit", stepping: data, memories: {} };
    send("cpu.getAllRegs");
    return;
  }
  if (data.event === "cpu.getAllRegs" && collecting && current) {
    const gpr = Array.isArray(data.categories) ? data.categories.find((category) => category.name === "GPR") : null;
    if (!gpr) return finish(1, "OBJECT_WATCH_NO_GPR");
    current.registers = Object.fromEntries(gpr.registerNames.map((name, index) => [name, gpr.uintValues[index]]));
    queue("object", address - 0x20, size + 0x80);
    queue("code", Number(current.registers.pc) - 0x20, 0x60);
    if (readablePointer(current.registers.sp)) queue("stack", current.registers.sp, 0x180);
    const seen = new Set();
    current.pointerRegisters = {};
    for (const name of ["a0", "a1", "a2", "a3", "v0", "v1", "s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7", "fp", "ra"]) {
      const value = Number(current.registers[name]);
      if (!readablePointer(value) || seen.has(value)) continue;
      seen.add(value);
      current.pointerRegisters[name] = value;
      queue(`reg_${name}`, value, 0x100);
    }
    nextRead();
    return;
  }
  if (data.event === "memory.read" && collecting && current && pending.length) {
    const request = pending.shift();
    current.memories[request.label] = { address: request.address, size: request.size, base64: data.base64 || null };
    nextRead();
  }
};

