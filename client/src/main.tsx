import { createRoot } from "react-dom/client";
import "./styles/tokens.css";
import "./styles/base.css";
import "./styles/game.css";

const root = createRoot(document.getElementById("root")!);
if (location.hash === "#sound-test") {
  const { SoundTest } = await import("./screens/SoundTest");
  root.render(<SoundTest />);
} else {
  const { App } = await import("./App");
  root.render(<App />);
}
