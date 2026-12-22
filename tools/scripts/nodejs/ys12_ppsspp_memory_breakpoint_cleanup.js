#!/usr/bin/env node

const port = Number(process.argv[2]);
const address = Number(process.argv[3]);
const size = Number(process.argv[4]);
if (![port, address, size].every(Number.isInteger) || port <= 0 || size <= 0) {
  console.error("Usage: node ys12_ppsspp_memory_breakpoint_cleanup.js <port> <address> <size>");
  process.exit(2);
}
const socket = new WebSocket(`ws://127.0.0.1:${port}/debugger`, "debugger.ppsspp.org");
const timer = setTimeout(() => { console.error("MEMORY_CLEANUP_TIMEOUT"); process.exitCode = 1; socket.close(); }, 10000);
socket.onopen = () => socket.send(JSON.stringify({ event: "memory.breakpoint.remove", address, size }));
socket.onerror = () => { clearTimeout(timer); process.exitCode = 1; };
socket.onmessage = (message) => {
  let data;
  try { data = JSON.parse(message.data); } catch (_) { return; }
  if (data.event === "memory.breakpoint.remove") {
    socket.send(JSON.stringify({ event: "cpu.resume" }));
    clearTimeout(timer);
    console.log("MEMORY_CLEANUP_OK");
    socket.close();
  } else if (data.event === "error") {
    console.error(JSON.stringify(data));
    clearTimeout(timer);
    process.exitCode = 1;
    socket.close();
  }
};

