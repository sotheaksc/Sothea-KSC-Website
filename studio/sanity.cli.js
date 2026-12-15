import { defineCliConfig } from "sanity/cli";
import { projectId, dataset } from "./project.js";

export default defineCliConfig({
  api: {
    projectId,
    dataset,
  },
  deployment: {
    appId: "wjdyfeh9nhsd06mlp3vuk5uv",
    autoUpdates: true,
  },
});
