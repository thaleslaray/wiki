import { bindings, defineConfig } from "cf/config";
import * as entrypoint from "./src/index.ts" with { type: "cf-worker" };

export default defineConfig({
  worker: {
    name: "wiki-caixa",
    entrypoint,
    compatibilityDate: "2026-12-01",
    env: {
      CAIXA: bindings.kv({ id: "5050b1e9a90b4eb6979a4f799aebb286" }),
      TOKEN: bindings.secret(),
    },
  },
});
