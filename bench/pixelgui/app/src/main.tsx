// A test app for puritty: static colored boxes, text, and one small
// animated bar, so a patching presenter sends little and a full one a lot.
import fs from "node:fs";
import { Box, Text, createRoot } from "@zenbu-labs/pixel";

const seconds = Number(process.env.PIX_SECONDS ?? "6");
const root = createRoot({
  name: "pixtest",
  onKey(event) {
    if (event.kind === "release") return;
    if (event.key === "q" || (event.mods.ctrl && event.key === "c")) { root.stop(); return true; }
  },
});

let tick = 0;
const colors = ["#e06c75", "#98c379", "#e5c07b", "#61afef", "#c678dd", "#56b6c2"];

function App({ tick }: { tick: number }) {
  const pct = (tick % 100);
  return (
    <Box style={{ width: "100%", height: "100%", flexDirection: "column", background: "#10131c", padding: 16, gap: 12 }}>
      <Text style={{ color: "#dae2f1", wrap: false }}>pixtest: frame {tick}</Text>
      <Box style={{ flexDirection: "row", height: 80 }}>
        {colors.map((c) => <Box key={c} style={{ width: 80, height: 60, background: c, border: { width: 2, color: "#ffffff" } }} />)}
      </Box>
      <Box style={{ height: 24, width: "100%", background: "#22283a" }}>
        <Box style={{ height: 24, width: `${pct}%`, background: "#83efd0" }} />
      </Box>
      <Text style={{ color: "#83efd0", wrap: false }}>q quits</Text>
    </Box>
  );
}

// The mouse scene (PIX_SCENE=mouse): six boxes lit while the pointer is
// over them, a click count, and every event written to PIX_EVENTS.
const events = process.env.PIX_EVENTS;
const note = (line: string) => { if (events) fs.appendFileSync(events, line + "\n"); };
let hovered = -1, clicks = 0, moves = 0;
function MouseScene() {
  return (
    <Box style={{ width: "100%", height: "100%", flexDirection: "column", background: "#10131c", padding: 16, gap: 12 }}
         onMouseMove={(e) => { moves++; note(`move ${Math.round(e.x)} ${Math.round(e.y)}`); }}
         onWheel={(e) => { note(`wheel ${JSON.stringify(e)}`); }}
         onDrag={(e) => { note(`drag ${JSON.stringify(e)}`); }}
         onPointer={(e) => { if (e.kind !== "move") note(`pointer ${e.kind} ${e.button} ${Math.round(e.x)} ${Math.round(e.y)}`); }}>
      <Text style={{ color: "#dae2f1", wrap: false }}>clicks {clicks} moves {moves}</Text>
      <Box style={{ flexDirection: "row", height: 80, gap: 8 }}>
        {colors.map((c, i) => <Box key={c}
          onMouseEnter={() => { hovered = i; note(`enter ${i}`); render(); }}
          onMouseLeave={() => { if (hovered === i) hovered = -1; note(`leave ${i}`); render(); }}
          onClick={(e) => { clicks++; note(`click ${i} ${Math.round(e.x)} ${Math.round(e.y)}`); render(); }}
          style={{ width: 80, height: 60, background: hovered === i ? "#ffffff" : c }} />)}
      </Box>
    </Box>
  );
}
const scene = process.env.PIX_SCENE ?? "anim";
const render = () => root.render(scene === "mouse" ? <MouseScene /> : <App tick={tick} />);
render();
if (scene === "mouse") {
  setTimeout(() => root.stop(), seconds * 1000);
} else {
const timer = setInterval(() => { tick++; render(); }, 33);
const hold = Number(process.env.PIX_HOLD ?? "3");
// then a fixed frame (tick 50: the bar half full), held for a screenshot
setTimeout(() => { clearInterval(timer); tick = 50; render(); setTimeout(() => root.stop(), hold * 1000); }, seconds * 1000);
}
