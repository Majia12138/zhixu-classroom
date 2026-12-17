import app from "../worker/index.js"
import { classroomServer } from "./http.mjs"
import { bindings, rpcFor } from "./postgres.mjs"

export function create(config, send) {
  const env = bindings(rpcFor(config, send), config.ACTIVATION_HASHES)
  return classroomServer(app, env, config.ZHIXU_ORIGIN)
}
