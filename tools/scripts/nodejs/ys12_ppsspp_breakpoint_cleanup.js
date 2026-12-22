#!/usr/bin/env node

const port = Number(process.argv[2]);
const addresses = process.argv.slice(3).map(Number);
if (!Number.isInteger(port) || !addresses.length || !addresses.every(Number.isInteger)) {
  console.error("Usage: node ys12_ppsspp_breakpoint_cleanup.js <port> <address> [...]");
  process.exit(2);
}
const socket = new WebSocket(`ws://127.0.0.1:${port}/debugger`, "debugger.ppsspp.org");
let index = 0;
const timer = setTimeout(() => { console.error("CLEANUP_TIMEOUT"); process.exitCode = 1; socket.close(); }, 10000);
function next() {
  if (index >= addresses.length) {
    socket.send(JSON.stringify({ event: "cpu.resume" }));
    clearTimeout(timer);
    console.log(`CLEANUP_OK count=${addresses.length}`);
    socket.close();
    return;
  }
  socket.send(JSON.stringify({ event: "cpu.breakpoint.remove", address: addresses[index++] }));
}
socket.onopen = next;
socket.onerror = () => { clearTimeout(timer); process.exitCode = 1; };
socket.onmessage = (message) => {
  let data;
  try { data = JSON.parse(message.data); } catch (_) { return; }
  if (data.event === "cpu.breakpoint.remove") next();
  else if (data.event === "error") { console.error(JSON.stringify(data)); clearTimeout(timer); process.exitCode = 1; socket.close(); }
};
