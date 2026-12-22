import { defineConfig } from "@neon/config/v1";

export default defineConfig({
  buckets: {
    documents: { access: "private" },
  },
});
