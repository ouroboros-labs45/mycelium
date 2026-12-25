import { Config } from "@remotion/cli/config";

// Shared 4-core box: never take more than 2 render threads.
Config.setConcurrency(2);
Config.setOverwriteOutput(true);
Config.setVideoImageFormat("png");
Config.setCodec("h264");
Config.setPixelFormat("yuv420p");
Config.setCrf(16);
