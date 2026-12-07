import { createRoot } from "react-dom/client";
import { SoundTest } from "./screens/SoundTest";
import "./styles/tokens.css";
import "./styles/base.css";

createRoot(document.getElementById("root")!).render(<SoundTest />);
