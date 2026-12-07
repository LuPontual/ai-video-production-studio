// Remotion CLI config (used by `npx remotion studio|render`). Programmatic renders use scripts/render.mjs,
// which mirrors these settings and records them in the render manifest.
import { Config } from "@remotion/cli/config";

Config.setVideoImageFormat("jpeg");
Config.setCodec("h264");
Config.setPixelFormat("yuv420p");
Config.setCrf(18);
Config.setColorSpace("bt709"); // tv-range yuv420p (QA rejects yuvj420p)
Config.setOverwriteOutput(true);
// Bundled browser download (remotion.media) is blocked in the cloud sandbox; scripts/render.mjs
// resolves a local chrome-headless-shell instead. Set REMOTION_BROWSER_EXECUTABLE for CLI renders.
if (process.env.REMOTION_BROWSER_EXECUTABLE) {
  Config.setBrowserExecutable(process.env.REMOTION_BROWSER_EXECUTABLE);
}
