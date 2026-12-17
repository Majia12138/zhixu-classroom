import app from "../worker/index.js"
import { classroomServer } from "./http.mjs"
import { bindings, rpcFor } from "./postgres.mjs"

export function create(config, send) {
  // The CloudBase CLI interprets JSON-shaped variable values as objects.
  const hashes = config.ZHIXU_ACTIVATION_B64
    ? Buffer.from(config.ZHIXU_ACTIVATION_B64, "base64").toString("utf8")
    : config.ACTIVATION_HASHES
  const env = bindings(rpcFor(config, send), hashes)
  return classroomServer(app, env, config.ZHIXU_ORIGIN)
}
