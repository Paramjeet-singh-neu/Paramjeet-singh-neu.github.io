module.exports = function config(request, response) {
  const worker = String(process.env.WORKER_URL || "").trim().replace(/\/$/, "");
  response.setHeader("Content-Type", "application/javascript; charset=utf-8");
  response.setHeader("Cache-Control", "no-store");
  response.status(200).send("window.COACHME_WORKER=" + JSON.stringify(worker) + ";\n");
};
